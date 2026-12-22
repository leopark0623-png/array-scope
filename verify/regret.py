"""Account for a schedule's gap by fixing its choices in chronological order."""
from functools import lru_cache
from .edges import require
from .launch import choices, initial


def attribute(job,stop,waits):
    """Return optimal collection edge and (tick, before, after, two witnesses).

    The executed path is a feasible continuation of each of its prefixes,
    so stopping the search at its last collect preserves every queried value.
    """
    require(type(stop) is int and job.begin<stop<=job.begin+256,'bad replay horizon')
    require(all(type(t) is int for t in waits) and list(waits)==sorted(set(waits)),
            'invalid wait list')

    @lru_cache(None)
    def best(t,state):
        n,queue,_,_ = state
        remaining = job.count-n+len(queue)
        if not remaining:
            return t-1,0,()
        if remaining>stop-t+1:
            return stop+1,0,()
        paths = []
        for skip,nxt in enumerate(choices(job,t,state)):
            end,count,tail = best(t+1,nxt)
            paths.append((end,count+skip,(t,)+tail if skip else tail))
        return min(paths)

    state = initial(job)
    optimum = best(job.begin,state)[0]
    prefix = ()
    records = []
    for t in range(job.begin,stop+1):
        require(state[0]<job.count or state[1],'late stop')
        steps = choices(job,t,state)
        skip = int(t in waits)
        require(skip<len(steps),'ineligible wait')
        previous = state
        state = steps[skip]
        if len(steps)==2:
            before,_,a = best(t,previous)
            after,_,b = best(t+1,state)
            require(before<=after<=stop,'bad continuation')
            old = prefix+a
            if skip:
                prefix += (t,)
            records.append((t,before,after,old,prefix+b))
    best.cache_clear()
    require(state[0]==job.count and not state[1] and prefix==tuple(waits),'incomplete path')
    require(sum(y-x for _,x,y,_,_ in records)==stop-optimum,'gap mismatch')
    return optimum,records
