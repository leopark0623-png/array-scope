"""Choose a single tile order before the joint memory phase is known."""
import argparse
import json
from math import factorial

from phase import Scheduler

MAX_SCORES = 1_000_000


def routes(model):
    """Yield (path, read bytes, elapsed clocks by offset) in tile ID order."""
    period = model.period
    if model.count > 8 or factorial(model.count)*period > MAX_SCORES:
        raise ValueError('limit is eight tiles and 1,000,000 route/offset pairs')

    def visit(path, remaining, clocks, tags, traffic):
        if not remaining:
            times = tuple(model.finish(t, path[-1])-i for i,t in enumerate(clocks))
            yield path, traffic, times
            return

        # Group only within this exact prefix. A whole period changes the
        # absolute clock but preserves the duration of the next transition.
        phases = [t % period for t in clocks]
        unique = sorted(set(phases))
        for tile in remaining:
            duration = {}
            for phase in unique:
                end, updated, amount = model.advance(phase, tags, tile)
                # Cache changes and total input bytes depend only on the path.
                duration[phase] = end-phase
            following = [t+duration[p] for t,p in zip(clocks, phases)]
            yield from visit(path+(tile,), tuple(x for x in remaining if x != tile),
                             following, updated, traffic+amount)

    yield from visit((), tuple(range(model.count)), range(period), (), 0)


def analyze(model, budget=None):
    if budget is not None and (type(budget) is not int or budget < 1):
        raise ValueError('budget must be a positive whole number of clocks')
    rows = list(routes(model))
    # Per-offset reference can choose a different path for every start.
    winners = [min(rows, key=lambda row: (row[2][i],row[1],row[0]))
               for i in range(model.period)]
    opt = [row[2][i] for i,row in enumerate(winners)]

    def pack(row):
        path, traffic, times = row
        gaps = [t-o for t,o in zip(times,opt)]
        peak = max(gaps)
        return dict(path=list(path), read_bytes=traffic, cycles=list(times),
                    regret=gaps, max_regret=peak, worst=max(times),
                    total=sum(times), worst_offsets=[i for i,g in enumerate(gaps)
                                                     if g==peak])

    def choose(metric, pool=rows):
        def key(row):
            path, traffic, times = row
            return metric(times),sum(times),traffic,path
        return pack(min(pool,key=key)) if pool else None

    def regret(times):
        return max(t-o for t,o in zip(times,opt))

    # The reference always includes all routes, even for tight budgets.
    feasible = rows if budget is None else [r for r in rows if max(r[2]) <= budget]
    return dict(budget=budget, feasible=len(feasible), constrained=choose(regret,feasible),
                period=model.period, routes=len(rows), pairs=len(rows)*model.period,
                oracle=dict(cycles=opt, paths=[list(row[0]) for row in winners]),
                nominal=pack(winners[0]), deadline=choose(max), average=choose(sum),
                robust=choose(regret))


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    for dim in 'mkn':
        parser.add_argument(dim,type=int)
    for name, default in dict(size=4,cache=2,bandwidth=8,stage=0,stalls=0).items():
        parser.add_argument('--'+name,type=int,default=default)
    parser.add_argument('--read-ready',default='1')
    parser.add_argument('--write-ready',default='1')
    parser.add_argument('--budget',type=int,help='maximum clocks allowed at every offset')
    options = vars(parser.parse_args())
    budget = options.pop('budget')
    try:
        result = analyze(Scheduler(**options),budget)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
