"""Minimize worst elapsed clocks with a single layout sequence for all offsets."""
from typing import NamedTuple

from partition import Plan, _problem


class Decision(NamedTuple):
    worst: int
    switches: int
    wait: int
    splits: tuple
    profile: tuple
    states: tuple


def rotate(opts, offset):
    """All readiness masks share one unknown absolute starting time."""
    return opts[:6]+tuple(s[offset%len(s):]+s[:offset%len(s)] for s in opts[6:])


def _primitive(mask):
    for n in range(1,len(mask)+1):
        if mask[:n]*(len(mask)//n)==mask:
            return mask[:n]
    return mask


def _advance(arrivals, gen, layout, setup, period, duration):
    # Distinct starts can reach the same mask position. Only the latest
    # elapsed time in each group can determine a worst-case completion.
    after = {}
    for phase,elapsed in arrivals:
        # Each orbit occupies a separate block of period consecutive keys.
        block,local = divmod(phase,period)
        step = setup+duration[block](gen,(local+setup)%period,layout)
        key = block*period+(local+step)%period
        arrival = elapsed+step
        after[key] = max(after.get(key,arrival),arrival)
    return tuple(sorted(after.items()))


def _profile(splits, cost, period, duration, wait=0):
    """Expand the selected plan to recover every individual reset and finish."""
    changes = sum(a!=b for a,b in zip(splits,splits[1:]))
    for offset in range(period):
        t = 0
        for gen,layout in enumerate(splits):
            if gen and splits[gen-1]!=layout:
                t += cost
            if gen==2:
                t += wait
            t += duration(gen,(offset+t)%period,layout)
            if gen==1:
                reset = t-1
        yield Plan(t,changes,splits,reset)


def choose(jobs, opts, capacity, cut, cost, fixed=False, max_wait=0):
    """Select before learning phase. Break ties by changes, wait, then layouts."""
    if len(opts)!=9 or any(type(s) is not str or not 1<=len(s)<=64 for s in opts[6:]):
        raise ValueError('expected three masks of 1 to 64 bits')
    reduced = opts[:6]+tuple(_primitive(s) for s in opts[6:])
    layouts,period,duration = _problem(jobs,reduced,capacity,cut,cost)
    if period>128 or len(layouts)>32:
        raise ValueError('blind search limited to 128 phases and 32 layouts')
    winner,counts = _search(layouts,period,(duration,),cost,fixed,max_wait)
    profile = tuple(_profile(winner[3],cost,period,duration,winner[2]))
    if max(p.cycles for p in profile)!=winner[0]:
        raise RuntimeError('compressed and expanded bounds disagree')
    return Decision(*winner,profile,counts)


def _search(layouts, period, duration, cost, fixed, max_wait):
    """One common policy, with a service table per relative alignment."""
    if type(max_wait) is not int or not 0<=max_wait<=4096:
        raise ValueError('invalid retry delay')
    # A full extra mask period cannot change service and only adds clocks.
    waits = range(min(max_wait+1,period))
    initial = tuple((i,0) for i in range(period*len(duration)))
    frontier = {(None,initial):(0,0,())}
    counts = []
    winner = None
    for gen in range(3):
        following = {}
        for (last,shape),(base,changes,path) in frontier.items():
            for layout in ([last] if fixed and gen else layouts):
                switch = int(gen>0 and last!=layout)
                if gen==2:
                    for wait in waits:
                        arrivals = _advance(shape,gen,layout,switch*cost+wait,period,duration)
                        peak = max(t for _,t in arrivals)
                        candidate = (base+peak,changes+switch,wait,path+(layout,))
                        if winner is None or candidate<winner:
                            winner = candidate
                    continue
                arrivals = _advance(shape,gen,layout,switch*cost,period,duration)
                peak = max(t for _,t in arrivals)
                candidate = (base+peak,changes+switch,path+(layout,))
                # Future service depends on phase and the most recent split.
                # An additive shift across all elapsed times persists to the end.
                key = layout,tuple((ph,t-peak) for ph,t in arrivals)
                if key not in following or candidate<following[key]:
                    following[key] = candidate
        frontier = following
        if gen<2:
            counts.append(len(frontier))
    return winner,tuple(counts)
