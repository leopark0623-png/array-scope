"""Choose three two-clock pauses before the initial phase or policy is known."""
from itertools import combinations
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from examples.finite_schedule import PERIOD, table


def search(rows):
    # The first job has no pause. Its cost cancels from each comparison with
    # the same scenario's minimum. Keep all distinct phases at this boundary.
    phases = sorted({(p+row[c]) % PERIOD for p, row in enumerate(rows) for c in (1, 3)})
    runs = [[0]*PERIOD]
    for _ in range(63):
        runs.append([t+rows[(p+t) % PERIOD][1] for p, t in enumerate(runs[-1])])

    def costs(a, b, c):
        before, second, third, last = runs[a-1], runs[b-a], runs[c-b], runs[64-c]
        times = []
        for p in phases:
            t = before[p]+2
            t += second[(p+t) % PERIOD]+2
            t += third[(p+t) % PERIOD]+2
            times.append(t+last[(p+t) % PERIOD])
        return times

    # Two passes avoid a candidates-by-scenarios matrix.
    lower = costs(1, 2, 3)
    for gaps in combinations(range(1, 64), 3):
        lower = list(map(min, lower, costs(*gaps)))

    def regret(gaps):
        return max(t-base for t, base in zip(costs(*gaps), lower))

    winner, runner_up = None, None
    for gaps in combinations(range(1, 64), 3):
        item = regret(gaps), gaps
        if winner is None or item < winner:
            runner_up, winner = winner, item
        elif runner_up is None or item < runner_up:
            runner_up = item
    return winner, runner_up, regret((16, 32, 48)), len(phases)


if __name__ == '__main__':
    first, second, uniform, states = search(table())
    print('Distinct first boundaries', states)
    print('Worst excess clocks and pause positions', first, second)
    print('Uniform worst excess clocks', uniform)
