"""Bound launch decisions when the trace sink may stretch one interval."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples import phase_admission as fixed
from examples import split_stall as split

DATA = ROOT / 'examples' / 'phase_slip.js'
PREFIX = 'const slippedBounds = '
CASES = range(10)
ARRIVALS = range(55)


def waveform(case):
    if type(case) is not int or case not in CASES:
        raise ValueError('expected a clock case from 0 to 9')
    bits = fixed.ready(case % 5)
    return bits if case < 5 else bits[:41] + '0' + bits[41:60]


def load():
    grid = fixed.load()
    rows = json.loads(DATA.read_text().removeprefix(PREFIX).removesuffix(';\n'))
    if [r[0] for r in rows] != split.STARTS or any(len(r) != 6 for r in rows):
        raise ValueError('incomplete slip sweep')
    for s, *cases in rows:
        grid[s].extend(cases)
    return grid


def replay(grid, start, case, metric, src=None):
    waveform(case)
    if type(start) is not int or start not in grid or metric not in ('joint','peer'):
        raise ValueError('invalid start or metric')
    end, mask, code, *edges = grid[start][case][int(metric == 'peer')]
    index, duration, second = split.holds(code)
    run = split.verify(src or split.baseline(), start, case % 5, tuple(edges), mask,
                       index, duration, True, second, stretch=case >= 5)
    split.require(run[metric] == end, 'incorrect peak')
    return dict(stretched=case >= 5, **run)


def bound(grid, deadline, samples=(), *, oracle=False):
    """Minimax over decisions that see the same prefix through t-1.

    Each call considers one arrival. The controller may also retain samples
    from before that arrival. Inside a decision, launching fixes the start
    for every indistinguishable case. Waiting lets the next sample split it.
    """
    if type(deadline) is not int or deadline <= 0:
        raise ValueError('invalid deadline')
    if any(type(t) is not int or t not in range(46) for t in samples):
        raise ValueError('sample edges must be in 0..45')
    signals = [waveform(i) for i in CASES]

    def divide(group, times):
        subsets = {}
        for i in group:
            key = tuple(signals[i][t] for t in times)
            subsets.setdefault(key, []).append(i)
        return [tuple(v) for v in subsets.values()]

    @lru_cache(None)
    def finish(t, group):
        if t > split.STARTS[-1]:
            return float('inf')
        if t in samples:
            wait = max(finish(t+1, sub) for sub in divide(group, (t,)))
        else:
            wait = finish(t+1, group)
        if t not in grid or any(grid[t][i][0][0] > deadline for i in group):
            return wait
        return min(wait, max(grid[t][i][1][0] for i in group))

    costs = []
    for a in ARRIVALS:
        groups = ([(i,) for i in CASES] if oracle else
                  divide(CASES, [t for t in samples if t < a]))
        costs.append(max(finish(a, g) for g in groups) - a)
    return max(costs)


def launches():
    keys = list(product(ARRIVALS, CASES))
    pulses = fixed.launches([(a, waveform(i)) for a, i in keys], robust=True)
    return dict(zip(keys, pulses, strict=True))


def sweep(workers, write):
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(split.merged, product(split.STARTS, [8]),
                             ['--phase-slip'] * len(split.STARTS)))
    raw = PREFIX + split.encode(rows).removeprefix(split.PHASE_PREFIX)
    if write:
        DATA.write_text(raw)
    else:
        split.require(DATA.read_text() == raw, 'stale slip sweep')
    print(sum(row[10] for group in rows for row in group), 'stretched histories')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group()
    action.add_argument('--write', action='store_true')
    action.add_argument('--sweep', action='store_true')
    action.add_argument('--replay', nargs=3, metavar=('START','CASE','METRIC'))
    cli.add_argument('--workers', type=int, choices=range(1,9), default=4)
    args = cli.parse_args()
    if args.write or args.sweep:
        sweep(args.workers, args.write)
    elif args.replay:
        try:
            s, i, k = args.replay
            print(json.dumps(replay(load(), int(s), int(i), k), indent=2))
        except ValueError as exc:
            cli.error(str(exc))
    else:
        g = load()
        print('joint  blind  sample40  sample43  prefix  oracle')
        for d in range(145,151):
            print(d, *(bound(g,d,m) for m in [(), (40,), (43,), range(46)]),
                  bound(g,d,oracle=True))
