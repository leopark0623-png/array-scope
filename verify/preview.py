"""Exact worst-case regret for a finite set of indistinguishable launch jobs."""
from collections import defaultdict
from functools import lru_cache

from .edges import require
from .launch import choices, initial, plan


def observe(job,t,state):
    """Current READY and visible slot, even when a reply is held."""
    pending = [(due,j,s) for j,(s,due) in enumerate(state[1]) if 0<=due<=t]
    return job.ready[t%len(job.ready)],min(pending)[2] if pending else -1


def greedy(job):
    state = initial(job)
    for t in range(job.begin,job.begin+128):
        state = choices(job,t,state)[0]
        if state[0]==job.count and not state[1]:
            return t
    raise ValueError('immediate schedule outside study horizon')


def solve(jobs,preview=0):
    """Return least excess clocks and one wait list per world.

    preview is the number of future READY bits available before each decision.
    None reveals the whole periodic READY mask. No mode reveals service time.
    """
    require(1<=len(jobs)<=16,'expected 1..16 worlds')
    require(preview is None or type(preview) is int and 0<=preview<=64,'bad preview')
    fixed = {(j.start,j.count,j.guard,j.bits,j.rotate,j.history) for j in jobs}
    require(len(fixed)==1,'different initial conditions')
    require(len({len(j.ready) for j in jobs})==1,'different mask lengths')
    begin = jobs[0].begin
    ends = tuple(map(greedy,jobs))
    opt = tuple(plan(j,t)[0] for j,t in zip(jobs,ends))
    upper = max(x-y for x,y in zip(ends,opt))
    require(max(opt)+upper<begin+192,'excessive horizon')

    def feasible(slack):
        @lru_cache(None)
        def search(t,worlds):
            groups = defaultdict(list)
            for i,state in worlds:
                job = jobs[i]
                left = job.count-state[0]+len(state[1])
                if left>opt[i]+slack-t+1:
                    return None
                look = len(job.ready)-1 if preview is None else preview
                bits = ''.join(job.ready[u%len(job.ready)] for u in range(t+1,t+1+look))
                groups[observe(job,t,state),bits].append((i,choices(job,t,state)))

            paths = {}
            for group in groups.values():
                width = len(group[0][1])
                require(all(len(edges)==width for _,edges in group),'hidden eligibility')
                # An observation permits a separate choice, but within it the
                # action must work in every world sharing this exact history.
                for skip in range(width):
                    active = tuple((i,e[skip]) for i,e in group
                                   if e[skip][0]<jobs[i].count or e[skip][1])
                    child = search(t+1,active) if active else {}
                    if child is not None:
                        for i,_ in group:
                            paths[i] = ((t,) if skip else ())+child.get(i,())
                        break
                else:
                    return None
            return paths

        result = search(begin,tuple((i,initial(j)) for i,j in enumerate(jobs)))
        search.cache_clear()
        return result

    low,high = -1,upper
    while high-low>1:
        mid = (low+high)//2
        if feasible(mid) is None:
            low = mid
        else:
            high = mid
    paths = feasible(high)
    require(paths is not None,'lost immediate solution')
    return high,opt,tuple(paths[i] for i in range(len(jobs)))
