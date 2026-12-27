"""One optional delayed trace pulse, with the onset chosen during a run."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples import split_stall as split
from examples.sink_stall import BINARY

DATA = ROOT / 'examples' / 'unknown_slip.js'
PREFIX = 'const onsetGrid = '
PHASES = range(5)
ARRIVALS = range(55)
METRICS = ('joint', 'peer', 'late-joint', 'late-peer')


def search(start, audit=False):
    mode = '--unknown-audit' if audit else '--unknown-slip'
    q = ''.join(f'{start} {p} {0 if audit else 8}\n' for p in PHASES)
    raw = subprocess.check_output([BINARY, mode], input=q, text=True)
    rows = [list(map(int, line.split())) for line in raw.splitlines()]
    split.require(len(rows) == 5 and all(len(r) == 27 and min(r[24:]) > 0 for r in rows),
                  'incomplete search output')
    return start, rows


def encode(grid):
    # Strip diagnostic counts, preserving all four six-field witnesses.
    return PREFIX + '[\n' + ',\n'.join(
        json.dumps([s, *[row[:24] for row in grid[s]]], separators=(',', ':'))
        for s in split.STARTS) + '\n];\n'


def load():
    rows = json.loads(DATA.read_text().removeprefix(PREFIX).removesuffix(';\n'))
    if [r[0] for r in rows] != split.STARTS or any(len(r) != 6 for r in rows):
        raise ValueError('incomplete onset grid')
    return {s: phases for s, *phases in rows}


def replay(grid, start, phase, metric, src=None, *, control=False):
    if (type(start) is not int or start not in grid or type(phase) is not int
            or phase not in PHASES or metric not in METRICS):
        raise ValueError('expected an open start, phase 0-4 and a known metric')
    k = METRICS.index(metric)
    end, a, b, mask, code, edge = grid[start][phase][6*k:6*k+6]
    if edge != -1 and not (0 < edge < end and edge % 5 == phase and (k < 2 or edge >= start)):
        raise ValueError('invalid pulse witness')
    index, duration, second = split.holds(code)
    onset = None if edge == -1 or control else edge
    run = split.verify(src or split.baseline(), start, phase, tuple(t for t in (a,b) if t >= 0),
                       mask, index, duration, True, second, onset=onset)
    if not control:
        split.require(run[METRICS[k % 2]] == end, 'peak mismatch')
    return dict(onset=onset, **run)


def plan(grid, limit, *, phase=None, late=False):
    """A fixed launch per arrival. Late rows restrict the adversary to unseen slips."""
    if (type(limit) is not int or limit < 1 or
            (phase is not None and (type(phase) is not int or phase not in PHASES))):
        raise ValueError('invalid limit or phase')
    phases = PHASES if phase is None else (phase,)
    j = 12 if late else 0
    options = [[s, [max(rows[p][j] for p in phases)],
                [max(rows[p][j+6] for p in phases)], None] for s,rows in sorted(grid.items())]
    return split.policy(options, limit)


def worst(plan):
    if any(r is None for r in plan):
        return float('inf')
    return max(r[2][0]-a for a,r in enumerate(plan))


def report(grid):
    print('joint limit | arrival only | initial phase given | causal lower bound')
    for d in range(146, 153):
        print(d, worst(plan(grid,d)), *(max(worst(plan(grid,d,phase=p,late=late))
                                             for p in PHASES) for late in (False, True)))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_mutually_exclusive_group()
    actions.add_argument('--sweep', action='store_true')
    actions.add_argument('--write', action='store_true')
    actions.add_argument('--replay', nargs=3, metavar=('START','PHASE','METRIC'))
    cli.add_argument('--workers', type=int, choices=range(1,9), default=4)
    args = cli.parse_args()
    if args.sweep or args.write:
        with ProcessPoolExecutor(args.workers) as pool:
            grid = dict(pool.map(search, split.STARTS))
        if args.write:
            DATA.write_text(encode(grid))
        else:
            split.require(DATA.read_text() == encode(grid), 'stale timing data')
        print(sum(r[24] for group in grid.values() for r in group), 'completed histories')
    elif args.replay:
        s, p, metric = args.replay
        try:
            g, src = load(), split.baseline()
            print(json.dumps([replay(g,int(s),int(p),metric,src,control=c)
                              for c in (True,False)], indent=2))
        except ValueError as exc:
            cli.error(str(exc))
    else:
        report(load())
