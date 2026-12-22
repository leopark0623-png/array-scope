"""Earliest read edges for a single-tag, fixed-latency FIFO."""
from .edges import require


def earliest(start, count, latency, mask, lifetime, bits, prior=(), blackout=None):
    """Relax slot ownership and use the earliest of all available keys.

    prior contains original transfer edges in chronological order, including
    discards that may outlast the reload starting the final job.
    The blackout removes one service edge in a pre-reset calculation.
    A zero lifetime gives the capacity-independent floor.
    """
    require(all(type(v) is int for v in (start,count,latency,lifetime,bits)) and
            start>=0 and 1<=count<=32 and 1<=latency<=64 and
            0<=lifetime<=64 and 0<=bits<=3, 'invalid capacity parameters')
    require(isinstance(mask,str) and '1' in mask and set(mask)<=set('01'), 'bad ready mask')
    require(blackout is None or (type(blackout) is int and blackout>=start), 'bad blackout')
    returns = list(prior)
    require(all(type(t) is int and t>=0 for t in returns) and
            all(x<y for x,y in zip(returns,returns[1:])), 'invalid prior transfers')
    # One tag. Stale traffic drains before issue, including same-edge refill.
    if returns:
        start = max(start,returns[-1])
    keys = 2 << bits
    issued = []
    for j in range(count):
        t = issued[-1]+1 if issued else start
        if j>=2:
            t = max(t,returns[-2])  # Collection before reservation on this edge.
        if len(returns)>=keys:
            t = max(t,returns[-keys]+lifetime)
        issued.append(t)
        accept = max(t+latency,returns[-1]+1 if returns else 0)
        while accept==blackout or mask[accept%len(mask)]=='0':
            accept += 1
        returns.append(accept)
    return list(zip(issued,returns[-count:]))


def rotated(cut, latency, mask, lifetime, bits):
    """Predict both jobs from inputs alone, including old reads crossing reset."""
    require(type(cut) is int and (cut==0 or 18<=cut<=32), 'early reset required')
    old = []
    if cut:
        candidates = earliest(17,32,latency,mask,lifetime,bits,blackout=cut)
        old = [(i,t) for i,t in candidates if i<cut]
    final = earliest(cut+17,32,latency,mask,lifetime,bits,[t for i,t in old])
    return old,final
