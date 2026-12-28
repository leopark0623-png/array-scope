"""Minimize four-bit single/pair collisions, keeping all singles identifiable."""
from functools import lru_cache
from itertools import combinations

from verify.local_write import active


def aliases(values):
    return sum((x^y) in values for x,y in combinations(values,2))


@lru_cache(maxsize=None)
def minimum(size):
    return min(aliases(g) for g in combinations(range(1,16),size))


def plan():
    """A lower bound over every possible assignment, then a fixed witness.

    In start order, the two ten-cell windows omit two different pairs
    from the twelve labels. The six-cell windows share four labels.
    Search only this construction. The lower bound has no such restriction.
    """
    bound = [minimum(len(active(s))) for s in range(10)]
    pool = set(range(4,16))
    order = sorted(range(16),key=lambda z:z//4+z%4)
    for core in combinations(sorted(pool),4):
        if aliases(core):
            continue
        pairs = [p for p in combinations(sorted(pool-set(core)),2)
                 if not aliases(core+p) and aliases(pool-set(p))==minimum(10)]
        for left,right in combinations(pairs,2):
            if set(left)&set(right):
                continue
            middle = tuple(sorted(pool-set(core+left+right)))
            seq = core+left+middle+right+core
            labels = [seq[order.index(i)] for i in range(16)]
            groups = [[labels[i] for i in active(s)] for s in range(10)]
            if (all(len(set(g))==len(g) for g in groups)
                    and [aliases(g) for g in groups]==bound):
                return labels,bound
    raise AssertionError('no fixed assignment found at the lower bound')


def projected(row, labels):
    value = 0
    for i,code in enumerate(labels):
        if row>>i & 1:
            value ^= code
    return value


def verify_plan(clean, runs):
    labels,bound = plan()
    signatures = {}
    achieved = [0]*10
    for run in runs:
        differences = [(t,projected(x,labels)^projected(y,labels))
                       for t,(x,y) in enumerate(zip(clean['low'],run['low'],strict=True))
                       if x!=y]
        if len(differences)!=1 or not differences[0][1]:
            raise AssertionError('unobservable delay')
        key = differences[0]
        if len(run['cells'])==1:
            if key in signatures:
                raise AssertionError('indistinguishable singles')
            signatures[key] = run['cells'][0]
        elif key in signatures:
            achieved[run['step']] += 1
    if len(signatures)!=64 or achieved!=bound:
        raise AssertionError('observed costs differ from lower bound')
    return dict(labels=labels,lower=bound,aliases=sum(achieved))
