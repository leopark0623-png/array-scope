"""Small counterexample set for a single shared interval and continuation."""
from itertools import combinations, product
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from examples.calendar_switch import timeline
from examples.late_feedback import ROOT, stationary, table
from examples.sample_time import calendar

# Phase, last moving job, last stationary job. Selected by eliminating
# redundant rows from the sweep. The proof only needs these twelve batches.
WITNESSES = [(2072,39,45), (1746,5,7), (2066,42,51), (1721,6,7),
             (146,37,45), (258,37,45), (2061,8,9), (1959,8,9),
             (1663,35,46), (1873,6,7), (112,37,45), (1734,40,54)]
PLANS = list(combinations(range(40,64), 2))
BASE = PLANS.index((40,51))
LIMIT = 1570


def cases(c, optimum, witnesses=WITNESSES):
    for p,a,b in witnesses:
        rows = calendar(c,0,a,b)
        ideal = optimum(rows,p)
        times = timeline(rows,p,True,(20,40,51))
        elapsed = [end+1-p for _,_,end in times[:39]]
        costs = [timeline(rows,p,True,(20,y,z))[-1][2]+1-p-ideal for y,z in PLANS]
        yield elapsed,costs


def reports(elapsed):
    d = elapsed[32]-elapsed[31]
    e = elapsed[38]
    return product(range(d-2,d+3), range(e-2,e+3))


def survivors(data, radius):
    """Necessary conditions only. A surviving plan still needs the full audit."""
    for i,j in combinations(range(39),2):
        samples = [(t[j]-t[i],costs) for t,costs in data]
        required = [span for span,costs in samples if costs[BASE]>LIMIT]
        # Expand once to cover every mandatory reading and once more for
        # observations that can land inside that smallest inclusive interval.
        lo,hi = min(required)-radius,max(required)+radius
        possible = [costs for span,costs in samples if lo-radius<=span<=hi+radius]
        plans = [plan for k,plan in enumerate(PLANS)
                 if all(row[k]<=min(LIMIT,row[BASE]) for row in possible)]
        if plans:
            yield i+1,j+1,lo,hi,plans


if __name__ == '__main__':
    sys.path.insert(0,str(ROOT/'tests'))
    from test_pause_frontier import optimum

    data = list(cases((table(),stationary()),optimum))
    for r in (5,6):
        result = list(survivors(data,r))
        print(f'±{r} clocks, {len(result)} timer pairs survive the twelve examples')
        for start,stop,lo,hi,plans in result:
            print(f'  jobs {start} to {stop}, readings {lo}..{hi}, {len(plans)} plans')
