"""Check paired bounds with independent single-run tables indexed by wall clock."""
from dataclasses import replace
from bisect import bisect_left
from functools import lru_cache
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from corner_plan import estimate
from examples.latency_step import profile
from examples.plan_check import require


def reference(d,k,job,i,read="10",starts=8):
    worst = [[0,0] for _ in range(starts)]
    evaluations = 0
    for j in range(4):
        p = replace(profile(j,i),read=read)

        def predict(n,first=None,second=None,trace=False):
            nonlocal evaluations
            events = [] if trace else None
            evaluations += 1
            end = estimate(d,k,job,p,decision_delay=1+n,events=events,
                           latency_step=first,latency_step2=second).cycles
            if trace:
                return end,tuple(e[1] for e in events if e[0]=='packet')
            return end

        base = [predict(n,trace=True) for n in range(starts)]
        # Starts with identical first grants have identical remaining work.
        roots = {}
        for n,(_,gs) in enumerate(base):
            owner = roots.setdefault(gs[0],n)
            require(base[owner]==base[n],"inconsistent grant alias")
        owners = [roots[gs[0]] for _,gs in base]

        @lru_cache(None)
        def after(n,r,s):
            grants = base[n][1]
            if r==len(grants):
                return base[n]
            return predict(n,(grants[r],s),trace=True)

        # Every later second change is inert in every schedule.
        horizon = max(after(n,r,s)[0] for n in roots.values()
                      for r in range(len(base[n][1])+1) for s in range(1,4))

        @lru_cache(None)
        def timeline(n,r,s,u):
            # The second change may precede the first affected grant.
            # In that interval apply both rotations at that one grant.
            t,gs = after(n,r,s)
            values = []
            for q in range(r,len(gs)):
                first = gs[r],s
                if q==r:
                    value = predict(n,(gs[r],(s+u)%4))
                else:
                    value = predict(n,first,(gs[q],u))
                values.extend([value]*(gs[q]+1-len(values)))
            values.extend([t]*(horizon+1-len(values)))
            return values

        for s,u in product(range(1,4),repeat=2):
            previous = None
            for clock in range(max(gs[-1] for _,gs in base)+2):
                indices = tuple(bisect_left(base[n][1],clock) for n in owners)
                # Later clocks with these same individual tables only
                # shorten the legal suffix for the second change.
                if indices==previous:
                    continue
                previous = indices
                baseline = timeline(0,indices[0],s,u)[clock+1:]
                for n in roots.values():
                    row = timeline(n,indices[n],s,u)[clock+1:]
                    worst[n][0] = max(worst[n][0],max(row))
                    worst[n][1] = max(worst[n][1],max(x-y for x,y in zip(row,baseline)))
            timeline.cache_clear()
        after.cache_clear()
    return [worst[n] for n in owners],evaluations


def check(d,k,job,read="10"):
    from launch_risk import paired
    fast = [paired(d,k,job,replace(profile(0,i),read=read),registered=True) for i in range(5)]
    total = 0
    for i in range(5):
        expected,count = reference(d,k,job,i,read,starts=9)
        total += count
        actual = [[v.value for v in row] for row in fast[i]]
        require(actual==expected,f'mismatch {d} {k} {job} {i}: {actual} vs {expected}')
    print(d,k,job,read,total,'corner planner calls, 45 start/READY pairs verified',flush=True)


if __name__=='__main__':
    for alignment in ('10','01'):
        check(2,1,'row',alignment)
        check(2,3,'column',alignment)
        check(4,3,'row',alignment)
