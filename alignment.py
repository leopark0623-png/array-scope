"""Exact minimax layouts when each periodic service starts independently."""
from itertools import product
from math import prod
from typing import NamedTuple

from blind import _primitive, _profile, _search
from partition import _problem


class Result(NamedTuple):
    worst: int
    switches: int
    wait: int
    splits: tuple
    profile: dict
    states: tuple
    orbits: tuple


def shift(opts, offsets):
    """Rotate the read, write and commit masks separately."""
    if len(offsets)!=3 or any(type(i) is not int for i in offsets):
        raise ValueError('expected three integer offsets')
    return opts[:6]+tuple(s[i%len(s):]+s[:i%len(s)] for s,i in zip(opts[6:],offsets))


def _orbits(lengths, period):
    seen = set()
    for origin in product(*(range(n) for n in lengths)):
        if origin in seen:
            continue
        family = tuple(tuple((i+t)%n for i,n in zip(origin,lengths)) for t in range(period))
        seen.update(family)
        yield family


def tables(jobs, opts, capacity, cut, cost):
    if len(opts)!=9 or any(type(m) is not str or not 1<=len(m)<=64 for m in opts[6:]):
        raise ValueError('expected three masks of 1 to 64 bits')
    reduced = opts[:6]+tuple(_primitive(m) for m in opts[6:])
    layouts,period,first = _problem(jobs,reduced,capacity,cut,cost)
    lengths = tuple(map(len,reduced[6:]))
    if prod(lengths)>128 or len(layouts)>32:
        raise ValueError('alignment search limited to 128 start triples and 32 layouts')
    orbits = tuple(_orbits(lengths,period))
    durations = (first,)+tuple(_problem(jobs,shift(reduced,o[0]),capacity,cut,cost)[2]
                              for o in orbits[1:])
    return layouts,period,orbits,durations


def expand(orbits, durations, splits, cost, wait):
    """Recover the completion and reset for each original start triple."""
    return {key:plan for orbit,duration in zip(orbits,durations)
            for key,plan in zip(orbit,_profile(splits,cost,len(orbit),duration,wait))}


def choose(jobs, opts, capacity, cut, cost, fixed=False, max_wait=0):
    layouts,period,orbits,durations = tables(jobs,opts,capacity,cut,cost)
    winner,states = _search(layouts,period,durations,cost,fixed,max_wait)
    plans = expand(orbits,durations,winner[3],cost,winner[2])
    if max(p.cycles for p in plans.values())!=winner[0]:
        raise RuntimeError('compressed and expanded bounds disagree')
    return Result(*winner,plans,states,orbits)
