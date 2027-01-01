"""Inclusive fair-bus latency from the first valid clock through the grant."""
from dataclasses import dataclass
from math import gcd


def validate(bits):
    if not isinstance(bits, str) or not 1 <= len(bits) <= 64 or '1' not in bits or set(bits) - set('01'):
        raise ValueError('expected 1 to 64 binary digits with at least one 1')


def _slot(bits, t, step=1):
    while bits[t % len(bits)] != '1':
        t += step
    return t


def _limits(read, write, t, start=None):
    """Validated masks. start is the first active clock after a clear, or None for steady state."""
    r, w = _slot(read, t), _slot(write, t)
    if write[r % len(write)] == '1':
        r = _slot(read, r + 1)
    if read[w % len(read)] == '1':
        prev = _slot(read, w - 1, -1)
        if (start is None or prev >= start) and prev < t and write[prev % len(write)] == '1':
            w = _slot(write, w + 1)
    return r - t + 1, w - t + 1


def table(read, write, start=None):
    validate(read)
    validate(write)
    period = len(read) * len(write) // gcd(len(read), len(write))
    base = start if start is not None else 0
    return [_limits(read, write, base + i, start) for i in range(period)]


def rotations(read, write):
    """Left shifts, ordered by the worse of the two channel maxima, then shift."""
    validate(write)
    rows = []
    for shift in range(len(write)):
        bits = write[shift:] + write[:shift]
        r, w = map(max, zip(*table(read, bits)))
        rows.append((max(r, w), shift, bits, r, w))
    return sorted(rows)


@dataclass(frozen=True)
class Offer:
    channel: str
    launch: int
    deadline: int
    payload: tuple


def monitor(job, run):
    """Audit a complete, clock-zero fair trace. Return grants and reset cancellations."""
    if job['bus'] != 'fair':
        raise ValueError('fair arbitration required')
    masks = job['read'], job['write']
    for bits in masks:
        validate(bits)
    start = 0
    held = [None, None]
    grants, cancelled = [], []
    for t, e in enumerate(run['trace']):
        if t != e['cycle']:
            raise AssertionError(f'clock {t} missing')
        if e['phase'] == 'reset':
            cancelled.extend((req, t) for req in held if req)
            held = [None, None]
            start = t + 1
            continue
        inp = e.get('input', e)
        for i, pin in enumerate((inp if inp['panel'] in ('A', 'B') else None,
                                 e if e['panel'] == 'C' else None)):
            key = pin and (pin['panel'], pin['target'], pin['offset'], pin['data'])
            if held[i] and key != held[i].payload:
                raise AssertionError(f'clock {t} unstable offer')
            if not pin:
                continue
            if held[i] is None:
                delay = _limits(*masks, t, start)[i]
                held[i] = Offer('RW'[i], t, t + delay - 1, key)
            if pin['ready']:
                if masks[i][t % len(masks[i])] != '1':
                    raise AssertionError(f'clock {t} grant without slot')
                grants.append((held[i], t))
                held[i] = None
            elif t >= held[i].deadline:
                raise AssertionError(f'clock {t} missed {held[i].channel} deadline')
    if any(held):
        raise AssertionError('unfinished trace')
    return grants, cancelled


def workload(read, write, reset=9999):
    from fair_bus import chain
    return dict(chain(), bus='fair', pack_ahead=None, ports=None, pack_banks=None,
                bank_timing=None, read=read, write=write, reset=reset)


if __name__ == '__main__':
    from argparse import ArgumentParser
    from fair_bus import capture
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('read', nargs='?', default='10000000')
    cli.add_argument('write', nargs='?', default='10000000')
    cli.add_argument('--matrix', action='store_true', help='also run the four-tile C++ example')
    args = cli.parse_args()
    try:
        choices = rotations(args.read, args.write)
    except ValueError as exc:
        cli.error(str(exc))
    print('shift write-mask R-limit W-limit' + (' R-peak W-peak clocks' if args.matrix else ''))
    for _, shift, bits, r, w in choices:
        row = [shift, bits, r, w]
        if args.matrix:
            job = workload(args.read, bits)
            run = capture(**job)
            if any(e['phase'] == 'reset' for e in run['trace']):
                cli.error('example exceeded the uninterrupted window')
            grants, _ = monitor(job, run)
            row.extend(max(t - x.launch + 1 for x, t in grants if x.channel == c) for c in 'RW')
            row.append(len(run['trace']))
        print(*row)
