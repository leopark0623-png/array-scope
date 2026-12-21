"""Lower bounds on misses with zero or one extra lookup clock."""
from collections import defaultdict
from itertools import product
from cap_search import FULL, DEADLINE, finish, targets
from replay_repairs import load


def bounds(cases,cost):
    groups = defaultdict(list)
    for addr,(t,r,w,k,j),before,clean in targets(cases):
        groups[addr].append(((t+cost,r,w,k,j),before,clean))
    best = {}
    possible = set()
    for caps in product(*(range(n+1) for n in FULL)):
        memo = {}
        for addr,group in groups.items():
            misses = lost = failed_clean = 0
            for args,base,clean in group:
                if args not in memo:
                    memo[args] = finish(caps,*args)
                if memo[args]<=DEADLINE:
                    possible.add(args)
                else:
                    failed_clean += clean
                    misses += not clean
                    lost += not clean and base<=DEADLINE
            if not failed_clean:
                a,b = best.get(addr,(len(group),len(group)))
                best[addr] = min(a,misses),min(b,lost)
    if best.keys()!=groups.keys():
        raise ValueError('no table preserves clean cases')
    # The first bound may use a different cap vector for each disturbance,
    # even when all observations available at reset are identical.
    informed = sum(args not in possible for group in groups.values() for args,_,_ in group)
    return informed,sum(a for a,b in best.values()),sum(b for a,b in best.values())


if __name__=='__main__':
    cases = load('disturbance','study')['cases']
    for cost in (0,1):
        print('added clocks, informed misses, table misses, minimum new misses',cost,*bounds(cases,cost))
