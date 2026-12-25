"""Match spill latency by generation, depth pass, output offset and operation."""
import argparse
import csv
import io
import json
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.reshape import checked_bounds
from verify.split_k import expected

JOBS = (
    ([[2, 3, 4]], [[5, 6, 7], [7, 8, 9], [2, 1, -2]]),
    ([[11, -2, 7]], [[7, 9, -1], [2, 4, 8], [5, 3, 6]]),
    ([[-128, 127, 5]], [[127, 4, -3], [127, 2, 8], [1, 0, -1]]),
)
# One depth element per pass. Read the prior prefix before extending it.
ORDER = tuple((k, pos, op) for k, ops in enumerate(('W', 'RW', 'R'))
              for pos in (0, 2) for op in ops)
CSV = ROOT / 'examples/pair-replay.csv'


def accesses(keep):
    return tuple(key for key in ORDER if not keep or key[1] == 2)


def compile_case(policy, slots, mask, second, delays, keep=False):
    """Compile three logical schedules to a single bounded --posted list."""
    if (policy not in ('address', 'alternate') or slots not in (2, 3)
            or type(keep) is not bool or (keep and slots != 2)
            or mask not in ('1', '0001') or type(second) is not int or not 23 <= second <= 38):
        raise ValueError('unsupported replay geometry')
    domain = {(g, *key) for g in range(3) for key in ORDER}
    if any(k not in domain or type(d) is not int or not 1 <= d <= 64
           for k, d in delays.items()):
        raise ValueError('invalid logical delay')
    args = (*JOBS[0], 1, 4 + 8*(slots + keep), ('1', '1', '1'))
    opts = dict(descriptor=True, reset=(12, second),
                replace=('overlap', '1', JOBS[1:], [1, 1]))
    prefix = ()
    for g in range(3):
        row = tuple(delays.get((g, *key), 1) for key in accesses(keep))
        # Future service cannot affect any issue before the next reset.
        stream = prefix + row + (1,)*(len(row)*(2-g))
        opts['posted'] = (policy, slots, stream, mask)
        if g < 2:
            cut = opts['reset'][g]
            events = expected(*args, **opts)['events']
            n = sum(e[0] in ('W', 'R') and e[4] for e in events[:cut])
            prefix = stream[:n]
    return args, opts


def audit(job, opts, delays, keep=False):
    """Rebuild pre-edge occupancy, store conflicts and direct dot products."""
    policy, slots, stream, mask = opts['posted']
    order = accesses(keep)
    live, replies, issues = {}, [], []
    g = index = peak = full = conflict = 0
    for t, (op, k, pos, width, fire, x, y) in enumerate(job['events']):
        if (op == 'X') != (t in opts['reset']):
            raise ValueError(f'bad reset at {t}')
        if op == 'X':
            g += 1
            index = 0
            continue
        if op in ('H', 'R', 'W'):
            if index >= len(order):
                raise ValueError('extra spill')
            base, offset, kind = order[index]
            addr = offset + 256*(g % 2 if policy == 'alternate' else 0)
            lanes = min(2, 3-offset)
            if (k, pos, width) != (base, addr, 4*lanes):
                raise ValueError(f'wrong destination at {t}')
            blocked = any(r[2:4] == ('W', addr) for r in live.values())
            reason = 1 if len(live) == slots else 2 if blocked else 0
            if reason:
                if (op, fire, x, y) != ('H', 0, reason, len(live)):
                    raise ValueError(f'wrong stall at {t}')
                full += reason == 1
                conflict += reason == 2
            elif op != kind or not fire:
                raise ValueError(f'wrong issue at {t}')
        if live and mask[t % len(mask)] == '1':
            tag = min(live, key=lambda i: (live[i][0], i))
            due, owner, kind, addr, u, v = live[tag]
            if due <= t:
                replies.append([t, tag, kind, addr, int(owner != g), u, v])
                del live[tag]
        if op in ('W', 'R'):
            tag = len(issues)
            key = (g, k, offset, op)
            delay = delays.get(key, 1)
            if tag >= len(stream) or stream[tag] != delay:
                raise ValueError(f'delay reassigned at {t}')
            a, b = JOBS[g]
            stop = k + int(op == 'W')
            data = [sum(a[0][i]*b[i][c] for i in range(stop))
                    for c in range(offset, offset+lanes)]
            data += [0]*(2-lanes)
            if [x, y] != (data if op == 'W' else [0, 0]):
                raise ValueError(f'wrong payload at {t}')
            live[tag] = (t+delay, g, op, pos, *data)
            issues.append((t, key, delay))
            index += 1
            peak = max(peak, len(live))
    if live or replies != job['returns'] or peak != job['peak']:
        raise ValueError('wrong spill service or occupancy')
    if g != 2 or index != len(order) or job['c'] != [-122, -258, 1395]:
        raise ValueError('incomplete final dot products')
    return issues, full, conflict


def replay(policy, slots, mask, second, delays, keep=False):
    args, opts = compile_case(policy, slots, mask, second, delays, keep)
    job, _ = checked_bounds(args, opts)
    issues, full, conflict = audit(job, opts, delays, keep)
    return dict(policy=policy, scratch=args[3], slots=slots, mask=mask, reset=second,
                commit=job['commit'][1], requests=len(issues), peak=job['peak'],
                full=full, conflict=conflict), issues, job


def experiment(slots, mask, second, middle, delay, keep=False, read=False):
    schedule = {(0, 0, 2, 'W'): delay, (1, 0, middle, 'W'): delay}
    if read:
        schedule = {(1, 1, middle, 'R'): delay}
    for policy in ('address', 'alternate'):
        row, issues, job = replay(policy, slots, mask, second, schedule, keep)
        yield dict(middle=middle, delay=delay, **row), issues, job


def sweep(samples):
    reference = {}
    layouts = ((2, False), (3, False), (2, True))
    for (slots, keep), mask, second, middle in product(layouts, ('1', '0001'), (23, 38, 31), (0, 2)):
        read = second == 31
        clocks, savings = [], []
        for d in range(1, 65):
            a, b = experiment(slots, mask, second, middle, d, keep, read)
            sample = [[r[k] for k in ('commit', 'requests', 'peak', 'full', 'conflict')]
                      for r, _, _ in (a, b)]
            samples.setdefault(f'{mask}-{second}-{middle}-{d}', []).append(sample)
            key = (mask, second, middle, d)
            if slots == 3:
                reference[key] = b[0]['commit']
            if keep:
                savings.append(reference[key] - b[0]['commit'])
            clocks.append(a[0]['commit'] - b[0]['commit'])
        yield dict(slots=slots, kept=2*keep, mode="read" if read else "writes", mask=mask, reset=second, middle=middle,
                   faster=sum(x > 0 for x in clocks), tied=clocks.count(0),
                   slower=sum(x < 0 for x in clocks), min_saved=min(clocks),
                   max_saved=max(clocks),
                   keep_over_slot_wins=sum(x > 0 for x in savings) if keep else '',
                   keep_over_slot_ties=savings.count(0) if keep else '',
                   keep_min=min(savings, default=''), keep_max=max(savings, default=''))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--slots', type=int, choices=(2, 3), default=2)
    p.add_argument('--keep', action='store_true', help='spend eight bytes on the first pair with two slots')
    p.add_argument('--mask', choices=('1', '0001'), default='0001')
    p.add_argument('--second', type=int, choices=range(23, 39), default=38)
    p.add_argument('--middle', type=int, choices=(0, 2), default=2)
    p.add_argument('--read', action='store_true', help='delay only the pass 1 read in job 1')
    p.add_argument('--delay', type=int, choices=range(1, 65), default=64)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true')
    group.add_argument('--write', action='store_true')
    args = p.parse_args()
    if args.keep and args.slots != 2:
        p.error('--keep requires two slots')
    if args.check or args.write:
        if len(sys.argv) != 2:
            p.error('the sweep uses fixed settings')
        samples = {}
        rows = list(sweep(samples))
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        js = CSV.with_suffix('.js')
        data = 'const pairSamples = ' + json.dumps(samples, separators=(',', ':')) + ';\n'
        if args.write:
            js.write_text(data, encoding='utf-8')
            CSV.write_text(buf.getvalue(), encoding='utf-8')
        elif CSV.read_text(encoding='utf-8') != buf.getvalue() or js.read_text(encoding='utf-8') != data:
            raise ValueError('sweep changed')
        print(buf.getvalue(), end='')
    else:
        for row, issues, job in experiment(args.slots, args.mask, args.second, args.middle, args.delay, args.keep, args.read):
            print(row)
            print('issue  reply  job  pass  offset  op  delay')
            replies = {r[1]:r[0] for r in job['returns']}
            for tag, (t, (g, k, offset, op), delay) in enumerate(issues):
                print(f'{t:5} {replies[tag]:6} {g:4} {k:5} {offset:7} {op:>3} {delay:6}')
