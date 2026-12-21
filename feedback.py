"""Minimax retry control using accepted reads and the observed reset clock."""
from itertools import product
from typing import NamedTuple

from alignment import shift, tables
from partition import Plan
from verify.retention import calendar


class Policy(NamedTuple):
    worst: int
    prefix: tuple
    bits: int
    modulus: int
    actions: tuple
    profile: dict
    addresses: dict


def _history(job,opts,layout,bits):
    if not bits:
        return 0
    slots,stage = layout
    d,order,_,width,_,holds,*masks = opts
    frames = calendar(job,0,0,d,order,slots,width,stage,holds,*masks)[2]
    if len(frames)<bits:
        raise ValueError('history exceeds first job')
    code = 0
    for e in frames[:bits]:
        code = 2*code+int(e['panel'] in ('A','B') and e['ready'])
    return code


def study(jobs, opts, capacity, cut, cost, observations, max_wait=4096, min_wait=0):
    """Solve several information budgets with one cache of service times.

    A pair (bits, modulus) describes a controller. Each action is a triple
    (slots, stage, wait). All clocks and arrays are zero-based.
    """
    if type(max_wait) is not int or type(min_wait) is not int or not 0<=min_wait<=max_wait<=4096:
        raise ValueError('invalid retry delay')
    if not observations:
        raise ValueError('no controllers requested')
    for bits,mod in observations:
        if (type(bits) is not int or type(mod) is not int or not 0<=bits<=6
                or not 1<=mod<=128 or (1<<bits)*mod>256):
            raise ValueError('invalid controller size')
    layouts,period,orbits,durations = tables(jobs,opts,capacity,cut,cost)
    waits = range(min_wait,min(min_wait+period,max_wait+1))
    width = max(bits for bits,_ in observations)
    starts = [(key,i,service) for group,service in zip(orbits,durations)
              for i,key in enumerate(group)]
    histories = {}
    if width:
        for first in layouts:
            for key,_,_ in starts:
                histories[first,key] = _history(jobs[0],shift(opts,key),first,width)
    best = {}
    informed = None
    for first,second in product(layouts,repeat=2):
        prefix = first,second
        arrivals = []
        for key,i,service in starts:
            t = service(0,i,first)+cost*(first!=second)
            t += service(1,(t+i)%period,second)
            arrivals.append((key,t-1,histories.get((first,key),0)))
        # A column is one legal retry choice applied to every possible start.
        columns = {}
        for last,wait in product(layouts,waits):
            setup = cost*(last!=second)+wait
            finishes = []
            for (_,i,service),(_,reset,_) in zip(starts,arrivals):
                t = reset+1+setup
                finishes.append(t+service(2,(t+i)%period,last))
            columns[(*last,wait)] = finishes
        # Optimistic lower bound even if all offsets were known at launch.
        individual = list(map(min,zip(*columns.values())))
        informed = individual if informed is None else list(map(min,individual,informed))
        for bits,mod in observations:
            groups = {}
            for n,(_,reset,code) in enumerate(arrivals):
                addr = (code >> (width-bits))*mod+reset%mod
                groups.setdefault(addr,[]).append(n)
            actions = [(*second,min_wait)]*((1<<bits)*mod)
            peak = 0
            for addr,indices in groups.items():
                score,_,_,action = min((max(times[n] for n in indices),a[:2]!=second,a[2],a)
                                       for a,times in columns.items())
                actions[addr] = action
                peak = max(peak,score)
            rank = (peak,first!=second,first,second)
            if (bits,mod) in best and best[bits,mod][0]<=rank:
                continue
            profile,addresses = {},{}
            for addr,indices in groups.items():
                action = actions[addr]
                for n in indices:
                    key,reset,_ = arrivals[n]
                    addresses[key] = addr
                    path = prefix+(action[:2],)
                    profile[key] = Plan(columns[action][n],(first!=second)+(second!=action[:2]),path,reset)
            best[bits,mod] = rank,Policy(peak,prefix,bits,mod,tuple(actions),profile,addresses)
    return {key:p for key,(_,p) in best.items()},max(informed)
