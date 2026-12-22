"""Exact bounded synthesis of five time-indexed, six-entry launch tables."""
from typing import NamedTuple

from .edges import require
from .launch import choices,initial
from .preview import greedy,observe


class Path(NamedTuple):
    ones: int
    zeros: int
    cycles: int


def paths(job,cold):
    """One partial truth assignment per legal path. Continue greedily after row 4."""
    def walk(t,state,ones,zeros):
        while t<job.begin+192:
            if state[0]==job.count and not state[1]:
                yield Path(ones,zeros,t+2)
                return
            steps = choices(job,t,state)
            row = t-job.begin-int(cold)
            if row<0:
                state = steps[-1]
            elif row<5 and len(steps)==2:
                ready,slot = observe(job,t,state)
                bit = 1 << (6*row+2*(slot+1)+int(ready))
                yield from walk(t+1,steps[1],ones|bit,zeros)
                zeros |= bit
                state = steps[0]
            else:
                state = steps[0]
            t += 1
        raise ValueError('window search exhausted')
    yield from walk(job.begin,initial(job),0,0)


def train(jobs,cold=True):
    """Minimize total cycles subject to no losses on any training input.

    Ties prefer bypass, then fewer wait bits, then the smaller unsigned word.
    The warm control assumes the word was available on the first edge.
    """
    require(type(cold) is bool and 1<=len(jobs)<=4,'bad training configuration')
    require(len({(j.start,j.count,j.guard,j.rotate,j.bits,j.history) for j in jobs})==1,
            'incompatible jobs')
    base = tuple(greedy(j)+3 for j in jobs)
    best = (sum(base),0,0,0)
    result = None,base
    candidates = [[p for p in paths(j,cold) if p.cycles<=limit]
                  for j,limit in zip(jobs,base,strict=True)]
    if not all(candidates):
        return result
    lower = [0]
    for group in reversed(candidates):
        lower.append(lower[-1]+min(p.cycles for p in group))

    def join(ones,zeros,costs):
        nonlocal best,result
        i = len(costs)
        if sum(costs)+lower[len(jobs)-i]>best[0]:
            return
        if i==len(jobs):
            key = sum(costs),1,ones.bit_count(),ones
            if key<best:
                best,result = key,(ones,costs)
            return
        for p in candidates[i]:
            if not ((p.ones & zeros) or (p.zeros & ones)):
                join(ones|p.ones,zeros|p.zeros,costs+(p.cycles,))
    join(0,0,())
    return result
