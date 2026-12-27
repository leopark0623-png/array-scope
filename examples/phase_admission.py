"""Minimize peer turnaround given a coarse observation of the trace sink."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples import split_stall as split

DATA = split.PHASE_DATA
BINARY = ROOT / 'build' / 'phase-admission'
PHASES = range(5)
ARRIVALS = range(55)


def load():
    rows = json.loads(DATA.read_text().removeprefix(split.PHASE_PREFIX).removesuffix(';\n'))
    if [r[0] for r in rows] != split.STARTS or any(len(r) != 6 for r in rows):
        raise ValueError('incomplete phase sweep')
    return {s: phases for s, *phases in rows}


def partitions(labels='0'):
    """Restricted growth strings name each grouping exactly once."""
    if len(labels) == 5:
        yield labels
        return
    for n in range(int(max(labels)) + 2):
        yield from partitions(labels + str(n))


def solve(grid, labels, deadline=145):
    """Plan from arrival and a fixed phase label available at arrival."""
    if labels not in partitions() or type(deadline) is not int or deadline <= 0:
        raise ValueError('expected canonical phase labels and a positive deadline')
    result = {}
    for label in sorted(set(labels)):
        group = [p for p in PHASES if labels[p] == label]
        options = []
        for s, rows in sorted(grid.items()):
            joint = max(rows[p][0][0] for p in group)
            peer = max(rows[p][1][0] for p in group)
            options.append([s, [joint], [peer], None])
        for a, choice in enumerate(split.policy(options, deadline)):
            if choice is None:
                return None
            result[a, label] = (choice[0], choice[2][0] - a)
    return result


def launches(cases, *, robust=False):
    data = ''.join(f'{a} {bits}\n' for a, bits in cases)
    out = subprocess.run([BINARY, '--slip'] if robust else [BINARY], input=data, text=True, capture_output=True, check=True)
    return list(map(int, out.stdout.splitlines()))


def ready(phase):
    return ''.join(str(int(t % 5 == phase)) for t in range(61))


def measure(grid, starts):
    joint = peer = 0
    for a in ARRIVALS:
        for p in PHASES:
            s = starts[a, p]
            if s not in grid or s < a:
                raise ValueError('illegal start')
            j, f = grid[s][p]
            joint = max(joint, j[0])
            peer = max(peer, f[0] - a)
    return joint, peer


def controller():
    keys = [(a, p) for a in ARRIVALS for p in PHASES]
    return dict(zip(keys, launches([(a, ready(p)) for a, p in keys]), strict=True))


def replay(grid, a, p, start, metric):
    if not (type(a) is int and a in ARRIVALS and type(p) is int and p in PHASES
            and type(start) is int and start in grid and start >= a
            and metric in ('joint', 'peer')):
        raise ValueError('invalid arrival, phase, start or metric')
    end, *inputs = grid[start][p][int(metric == 'peer')]
    run = split.witness(split.baseline(), start, [end, p, *inputs], True)
    split.require(run[metric] == end, 'witness mismatch')
    return dict(arrival=a, turnaround=run['peer'] - a, **run)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay', nargs=4, metavar=('ARRIVAL','PHASE','START','METRIC'))
    args = parser.parse_args()
    grid = load()
    if args.replay:
        a, p, s, metric = args.replay
        try:
            print(json.dumps(replay(grid, int(a), int(p), int(s), metric), indent=2))
        except ValueError as exc:
            parser.error(str(exc))
    else:
        for limit in range(145, 151):
            bounds = {}
            for labels in partitions():
                plan = solve(grid, labels, limit)
                if plan is not None:
                    bounds[labels] = max(cost for _, cost in plan.values())
            best = min(bounds.values())
            print(limit, 'blind', bounds.get('00000'), 'full', best,
                  'best binary labels', [k for k, v in bounds.items()
                                         if v == best and len(set(k)) == 2])
        print('sample edge 40, joint and turnaround', measure(grid, controller()))
