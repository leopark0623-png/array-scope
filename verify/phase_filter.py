"""Partition greedy queue traces by externally visible issue and offer slots."""
from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache

from .edges import require
from .launch import initial, choices
from .preview import observe


def advance(job, t, state):
    offer = observe(job, t, state)[1]
    nxt = choices(job, t, state)[0]
    issue = nxt[1][-1][0] if nxt[0] != state[0] else -1
    return (issue, offer), nxt


def observe_job(job):
    state = initial(job)
    result = []
    for t in range(job.begin, 64):
        event, state = advance(job, t, state)
        result.append(event)
        if state[0] == job.count and not state[1]:
            return tuple(result), t+3
    raise ValueError('observation crosses table boundary')


def partitions(jobs, length):
    """Count (last issue class, full class) pairs by splitting possible phases.

    All members in one group run on the same READY prefix. After the last
    grant, keep its class in the key so later merges preserve both decisions.
    """
    require(type(length) is int and 0 <= length <= 24, 'bad training horizon')
    require(jobs and all(j.begin == 7 and j.ready == '1'*64 and j.count == 4
                         for j in jobs), 'bad training fixture')
    low = [replace(j, ready='1'+'0'*63) for j in jobs]
    start = tuple((i, initial(j)) for i, j in enumerate(jobs))
    frontier = {(0, start): (1, '')}
    counts, witnesses = Counter(), {}
    for t in range(7, 64):
        @lru_cache(None)
        def step(i, state, bit):
            return advance((jobs if bit else low)[i], t, state)

        following = {}
        for (prior, group), (weight, sample) in frontier.items():
            variable = 8 <= t < 8+length
            for bit in ((1, 0) if variable else (1,)):
                prefix = sample+str(bit) if variable else sample
                buckets = defaultdict(list)
                for i, state in group:
                    event, nxt = step(i, state, bit)
                    buckets[event].append((i, nxt))
                for (issue, _), members in buckets.items():
                    state = members[0][1]
                    last = prior
                    if state[0] == 4 and issue >= 0:
                        last = sum(1 << i for i, _ in members)
                    if state[0] == 4 and not state[1]:
                        final = sum(1 << i for i, _ in members)
                        require(last and not final & ~last, 'candidate set grew')
                        counts[last, final] += weight << (length-len(prefix))
                        witnesses.setdefault((last, final), prefix.ljust(length, '1'))
                    else:
                        key = last, tuple(members)
                        old, example = following.get(key, (0, prefix))
                        following[key] = old+weight, example
        frontier = following
        if not frontier:
            break
    require(not frontier, 'unfinished training')
    for i in range(len(jobs)):
        require(sum(n for (_, f), n in counts.items() if f & (1 << i)) == 1 << length,
                'lost training words')
    return counts, witnesses
