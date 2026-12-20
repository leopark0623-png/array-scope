"""Exact search for a three-job layout under a shared input memory budget."""
from functools import lru_cache
from math import lcm
from typing import NamedTuple

from verify.retention import allocation, calendar


class Plan(NamedTuple):
    cycles: int
    switches: int
    splits: tuple
    reset: int


def choices(pool, slot):
    """Allow unused bytes. More lookahead can hurt when an offer must drain."""
    for lines in range(2, min(pool//slot, 128)+1):
        for stage in range(min(pool-lines*slot, 4096)+1):
            yield lines, stage


def _problem(jobs, opts, capacity, cut, cost):
    """Shared constraints and service table for both information models."""
    if len(jobs)!=3 or any(type(n) is not int for n in (capacity,cut,cost)):
        raise ValueError('expected three jobs and integer constraints')
    if not 0 <= cost <= 4096 or not 1 <= cut <= 4*len(jobs[1][0])*len(jobs[1][1][0]):
        raise ValueError('invalid setup cost or cut')
    d,order,_,width,_,holds,read,write,commit = opts
    if not (1<=d<=16 and 1<=width<=65536 and order in ('row','col','snake')
            and holds in (0,1)):
        raise ValueError('invalid mesh, transfer width, order or holds')
    if any(len(mask)>64 or not mask or '1' not in mask or set(mask)-set('01') for mask in (read,write,commit)):
        raise ValueError('invalid readiness')
    sizes = allocation(jobs,d,2,0)
    pool = capacity-sizes['bank_a']-sizes['bank_b']
    if pool < 2*sizes['slot']:
        raise ValueError('two slots do not fit')
    if pool > 64:
        raise ValueError('exact study limited to 64 input bytes')
    layouts = list(choices(pool,sizes['slot']))
    if len(layouts)>128:
        raise ValueError('exact study limited to 128 layouts')
    period = lcm(len(read),len(write),len(commit))

    @lru_cache(None)
    def duration(gen,phase,layout):
        slots,stage = layout
        local = (d,order,slots,width,stage,holds,read,write,commit)
        frames = calendar(jobs[gen],phase,gen,*local)[2]
        if gen==1:
            for i,e in enumerate(frames):
                if e['panel']=='C' and e['ready'] and e['pending']==cut:
                    return i+2  # Include the next edge, which cancels the job.
            raise ValueError('cut must end on an accepted output beat')
        return len(frames)

    return layouts,period,duration


def solve(jobs, opts, capacity, cut, cost, fixed=False):
    """Minimize elapsed clocks, then changes, then lexicographic layout.

    cut is the exact byte count accepted from generation 1 before reset.
    The search selects all three layouts, ignoring the two layout defaults.
    """
    layouts,period,duration = _problem(jobs,opts,capacity,cut,cost)
    frontier = {(None,0):Plan(0,0,(),-1)}
    for gen in range(3):
        following = {}
        for (last,_),prev in frontier.items():
            for layout in ([last] if fixed and gen else layouts):
                change = int(gen>0 and last!=layout)
                start = prev.cycles+change*cost
                end = start+duration(gen,start%period,layout)
                plan = Plan(end,prev.switches+change,prev.splits+(layout,),
                            end-1 if gen==1 else prev.reset)
                # At a cold boundary only the last split and mask phase
                # affect future service. Earlier equivalent prefixes dominate.
                key = layout,end%period
                if key not in following or plan < following[key]:
                    following[key] = plan
        frontier = following
    return min(frontier.values())
