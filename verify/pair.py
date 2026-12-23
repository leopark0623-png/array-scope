"""Exhaustive, fixed-prefix reference for the two-copy port."""
from .edges import require


def schedules(case, a, b):
    """Enumerate every legal pair of first presentations, even with idle cycles."""
    require(case.second_delay and 0 <= a < b, 'need two sources')
    awake = [t for t in range(b+1,b+case.lifetime+1)
             if t not in (case.first,case.second)]
    # Prefix count of handshakes available strictly before each candidate.
    before = {}
    count = 0
    for t in awake:
        before[t] = count
        count += case.mask[t % len(case.mask)] == '1'
    for x in awake:
        if a+case.echo_delay <= x <= a+case.lifetime:
            for y in awake:
                if y >= b+case.second_delay and before[x] != before[y]:
                    yield x,y


def select(case, a, b):
    # Rank all valid pairs independently. Minimize the first handshake,
    # then A's first offer. For B-first, defer B to its handshake edge.
    def cost(xy):
        x,y = xy
        transfer = next(t for t in range(min(x,y),max(x,y))
                        if t not in (case.first,case.second) and case.mask[t%len(case.mask)]=='1')
        return transfer,x,-y if y<x else y
    return min(schedules(case,a,b),default=None,key=cost)
