"""Choose a feedback timeout offline and reject masks with a paired slowdown."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path
import sys
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.setup_port import MASKS, fixture, monitor
from examples.reshape import checked_bounds
from verify.split_k import expected

DELAYS = (1, 2, 4, 8)
RESETS = tuple((x, x+g) for x, g in product(range(1, 5), range(1, 6)))
TEST = tuple(format(i, '05b') for i in range(1, 31))
CAP = 3
DATA = ROOT / 'examples/guard-data.js'


class Sample(NamedTuple):
    span: int
    stale: int
    cancelled: int
    idle: int


def simulate(delays, mask, resets, h, replay=False):
    """0 uses one tag. 1 is eager. Larger values use two tags and feedback."""
    if type(h) is not int or not 0 <= h <= 32:
        raise ValueError('invalid issue setting')
    args, opts = fixture(delays, resets, mask, 'rr', h if h > 1 else None)
    if h == 0:
        opts['tags'] = (1, *delays)
    if replay:
        job, bound = checked_bounds(args, opts)
        monitor(job, mask, 'rr')
        span = bound.observed
    else:
        job = expected(*args, **opts)
        span = job['cycles'] - 1 - resets[-1]
    if job['commit'][0] != 2 or job['c'] != [-16256]:
        raise ValueError('final job missing')
    stats = job['setup_port']
    # Both words of the last job transfer exactly once. Earlier jobs can
    # receive a reply before cancellation, so stale is a subset of cancelled.
    cancelled = stats['requests'] - 2
    stale = job['stale_fetch']
    if not 0 <= stale <= cancelled or stats['missed'] or stats['requests'] != stats['replies']:
        raise ValueError('inconsistent traffic')
    return Sample(span, stale, cancelled, stats['idle']), job


def batch(delays, masks, h, replay):
    return [simulate(delays, mask, resets, h, replay)[0]
            for mask in masks for resets in RESETS]


def penalties(base, rows):
    if not base or len(base) != len(rows):
        raise ValueError('unpaired inputs')
    return [r.span - b.span for b, r in zip(base, rows)]


def validate_pair(delays):
    if len(delays) != 2 or any(type(x) is not int or x not in DELAYS for x in delays):
        raise ValueError('delays must be 1, 2, 4 or 8')


def tune(delays, replay=False):
    validate_pair(delays)
    # A single timeout per ordered latency pair, independent of the test mask.
    base = batch(delays, MASKS, 1, replay)
    scores = []
    for h in range(1, 9):
        rows = base if h == 1 else batch(delays, MASKS, h, replay)
        if max(penalties(base, rows)) <= CAP:
            clocks, stale, cancelled, _ = map(sum, zip(*rows))
            scores.append((stale, cancelled, clocks, h))
    return min(scores)[-1]


def guard(delays, mask, h):
    """Decide before running the C++ job. Never use its actual reset dates."""
    validate_pair(delays)
    if not isinstance(mask, str) or mask not in TEST:
        raise ValueError('use a nonconstant five-bit mask')
    if type(h) is not int or not 1 <= h <= 8:
        raise ValueError('invalid candidate')
    if h == 1:
        return 1
    base = batch(delays, [mask], 1, False)
    trial = batch(delays, [mask], h, False)
    return 1 if max(penalties(base, trial)) > CAP else h


def summarize(base, rows):
    ds = penalties(base, rows)
    return [*map(sum, zip(*rows)), max(r.span for r in rows),
            min(ds), max(ds), sum(d > CAP for d in ds)]


def evaluate(delays, mask, h):
    chosen = guard(delays, mask, h)
    base = batch(delays, [mask], 1, True)
    trial = base if h == 1 else batch(delays, [mask], h, True)
    single = batch(delays, [mask], 0, True)
    ds = penalties(base, trial)
    if chosen != (1 if max(ds) > CAP else h):
        raise ValueError('reference and C++ disagree on fallback')
    return [*delays, mask, h, chosen, ds.index(min(ds)), ds.index(max(ds)),
            *[summarize(base, rows) for rows in (base, trial, single)]]


def sweep():
    table = {d: tune(d, True) for d in product(DELAYS, repeat=2)}
    rows = [evaluate(d, mask, h) for d, h in table.items() for mask in TEST]
    print('timeouts', list(table.values()))
    print('fallbacks', sum(r[3] != r[4] for r in rows), 'of', len(rows))
    print('policy, recovery sum, stale, cancelled, idle, peak, min/max delta, over cap')
    for k in ('eager', 'candidate', 'guarded', 'single'):
        data = [r[{'eager':7, 'candidate':8, 'guarded':7 if r[4]==1 else 8, 'single':9}[k]]
                for r in rows]
        cols = list(zip(*data))
        print(k, *map(sum, cols[:4]), max(cols[4]), min(cols[5]), max(cols[6]), sum(cols[7]))
    return 'const guardRows = ' + json.dumps(rows, separators=(',', ':')) + ';\n'


def replay_case(a, b, mask, first, second):
    if (first, second) not in RESETS:
        raise ValueError('first reset 1..4 and spacing 1..5 required')
    d = (a, b)
    h = tune(d)
    chosen = guard(d, mask, h)
    print('candidate', h, 'approved setting', chosen)
    for label, setting in [('eager', 1), ('candidate', h), ('single', 0)]:
        row, job = simulate(d, mask, (first, second), setting, True)
        print(label, row)
        for t, e in enumerate(job['events']):
            if e[0] == 'X':
                print(t, 'reset')
            elif e[0] == 'G' and e[4]:
                print(t, 'send', 'AB'[e[2]//8], 'tag', e[3])
            elif e[0] == 'G' and e[6]:
                print(t, 'discard' if e[1]!=e[7] else 'take', 'AB'[e[8]//8], 'tag', e[5])
            elif e[0] == 'V':
                print(t, 'publish', job['c'][0])


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true')
    group.add_argument('--write', action='store_true')
    group.add_argument('--case', nargs=5, metavar=('A', 'B', 'MASK', 'X1', 'X2'))
    args = p.parse_args()
    if args.check or args.write:
        actual = sweep()
        if args.write:
            DATA.write_text(actual, encoding='utf-8')
        elif DATA.read_text(encoding='utf-8') != actual:
            raise SystemExit('stale guard data')
    else:
        try:
            a, b, mask, x, y = args.case or ('8','4','00111','4','8')
            replay_case(int(a), int(b), mask, int(x), int(y))
        except ValueError as exc:
            p.error(str(exc))
