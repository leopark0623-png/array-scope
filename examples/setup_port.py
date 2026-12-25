"""Measure the cost of direction reservations during descriptor setup."""
from argparse import ArgumentParser
from collections import Counter
from itertools import product
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.fetch import case
from examples.reshape import checked_bounds

POLICIES = ('rr', 'fixed-r', 'fixed-p')
MASKS = ('1', '01', '101', '1001')


def fixture(delays, resets, service, policy, feedback=None):
    args, opts = case(mode='drain', resets=resets, fetch=None)
    opts.update(tags=(2, *delays), setup_port=(policy, service))
    if feedback is not None:
        opts['feedback'] = feedback
    return args, opts


def monitor(job, service, policy):
    """Count observed edges. No priority predictor or decoded tag state."""
    counts = Counter()
    waiting = set()
    for t, e in enumerate(job['events']):
        if e[0] == 'X':
            waiting.clear()
        if e[0] != 'G':
            continue
        valid = {k for k in (0, 1) if e[3+2*k] >= 0}
        fired = {k for k in (0, 1) if e[4+2*k]}
        if not fired <= valid or len(fired) > 1 or not waiting <= valid:
            raise ValueError(f'clock {t} invalid transfer or dropped demand')
        if service[t % len(service)] == '0':
            if fired:
                raise ValueError(f'clock {t} closed')
            counts['closed'] += 1
            continue
        if not waiting <= fired:
            raise ValueError(f'clock {t} direction bypassed twice')
        if policy == 'rr' and valid and not fired:
            raise ValueError(f'clock {t} wasted slot')
        waiting = valid-fired
        counts['contests'] += len(valid) == 2
        if fired:
            counts['requests' if 0 in fired else 'replies'] += 1
        else:
            counts['missed' if valid else 'idle'] += 1
    if waiting or any(job['setup_port'][k] != counts[k] for k in job['setup_port']):
        raise ValueError('port accounting or undischarged demand')


def compare(delays, resets, mask):
    rows = []
    for policy in POLICIES:
        job, timing = checked_bounds(*fixture(delays, resets, mask, policy))
        monitor(job, mask, policy)
        if job['commit'][0] != len(resets) or job['c'] != [-16256]:
            raise ValueError('expected both resets and final scalar')
        rows.append((job, timing.observed))
    return rows


def sweep():
    for mask in MASKS:
        rows = []
        for a, b, first, spacing in product(range(1,9), range(1,9), range(1,5), range(1,6)):
            second = first+spacing
            times = [n for _, n in compare((a,b), (first,second), mask)]
            rows.append((a,b,first,second,*times))
        print('mask', mask, 'cases', len(rows), 'peaks', [max(r[j] for r in rows) for j in (4,5,6)])
        for label, baseline in [('fixed-r', lambda r:r[5]), ('fixed-p', lambda r:r[6]),
                                ('best fixed per case', lambda r:min(r[5:]))]:
            delta = [r[4]-baseline(r) for r in rows]
            print(label, 'RR faster/tie/slower', sum(d < 0 for d in delta),
                  delta.count(0), sum(d > 0 for d in delta), 'range', min(delta), max(delta))
        print('RR slower than both', sum(r[4] > max(r[5:]) for r in rows))
        print('largest RR penalty vs slower fixed', max((r[4]-max(r[5:]), r) for r in rows), flush=True)


DEMOS = [((8,1),(1,3),'1'), ((3,1),(1,2),'01'), ((1,1),(1,4),'1')]


def dataset():
    cases = []
    for delays, resets, mask in DEMOS:
        runs = [dict(span=n, events=j['events'], stats=j['setup_port'],
                     stale=j['stale_fetch']) for j, n in compare(delays, resets, mask)]
        cases.append(dict(delays=delays, resets=resets, mask=mask, runs=runs))
    return 'const setups = ' + json.dumps(cases, separators=(',', ':')) + ';\n'


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    for name in ('sweep', 'write', 'check'):
        action.add_argument('--'+name, action='store_true')
    args = parser.parse_args()
    if args.sweep:
        sweep()
    elif args.check or args.write:
        path = ROOT / 'examples/setup-data.js'
        if args.write:
            path.write_text(dataset(), encoding='utf-8')
        elif path.read_text(encoding='utf-8') != dataset():
            raise SystemExit('stale setup data')
    else:
        for delays, resets, mask in DEMOS:
            print('latencies', delays, 'resets', resets, 'service', mask)
            for policy, (job, span) in zip(POLICIES, compare(delays, resets, mask)):
                print(policy, 'recovery', span, job['setup_port'])
