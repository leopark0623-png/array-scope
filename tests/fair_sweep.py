"""Observe stalled requests using raw opportunities, independently of the calendar."""
from collections import Counter

from pin_reference import check
from fair_bus import chain, shared, compare, decisions


def audit(job, run):
    held = [None, None]
    skipped = [0, 0]
    peak = [0, 0]
    for t, e in enumerate(run['trace']):
        if e['phase'] == 'reset':
            held = [None, None]
            skipped = [0, 0]
            continue
        inp = e.get('input', e)
        ports = [inp if inp['panel'] in ('A', 'B') else None, e if e['panel'] == 'C' else None]
        available = [bool(p and job[key][t % len(job[key])] == '1')
                     for p, key in zip(ports, ('read', 'write'))]
        if sum(bool(p and p['ready']) for p in ports) != int(any(available)):
            raise AssertionError(f'clock {t} idle or double grant')
        for i, p in enumerate(ports):
            key = p and (p['panel'], p['target'], p['offset'], p['data'])
            if held[i] and key != held[i]:
                raise AssertionError(f'clock {t} changed offer {i}')
            if not p:
                continue
            if p['ready']:
                if not available[i]:
                    raise AssertionError(f'clock {t} grant without slot')
                held[i], skipped[i] = None, 0
            else:
                held[i] = key
                skipped[i] += int(available[i])
                peak[i] = max(peak[i], skipped[i])
                if job['bus'] == 'fair' and skipped[i] > 1:
                    raise AssertionError(f'clock {t} repeated denial {i}')
    if any(held):
        raise AssertionError('pending offer after commit')
    return peak


def sweep():
    for case in (shared, chain):
        hist = Counter()
        maxima = [0]*4
        examples = {}
        for phase in range(7):
            for n in range(1, 32):
                mask = format(n, '05b')
                pair = compare(case, mask, phase)
                limits = []
                for job, run in pair:
                    audit_result = audit(job, run)
                    check(job, run)
                    limits.extend(audit_result)
                maxima = list(map(max, maxima, limits))
                a, b = [r for _, r in pair]
                if a['c'] != b['c'] or [x[1:] for x in a['stores']] != [x[1:] for x in b['stores']]:
                    raise AssertionError('numerical divergence')
                delta = len(a['trace'])-len(b['trace'])
                hist[delta] += 1
                examples.setdefault(delta, (phase, mask, len(a['trace']), len(b['trace'])))
        print(case.__name__, sorted(hist.items()), 'max denied slots', maxima)
        print(examples)


if __name__ == '__main__':
    sweep()
