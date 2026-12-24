"""A conservative clock budget independent of traces and operand values."""


def gap(mask):
    """Maximum clocks up to and including a grant, starting at any phase."""
    if not mask or '1' not in mask or set(mask)-set('01'):
        raise ValueError('no periodic service guarantee')
    return 1+max(map(len,(mask+mask).split('1')))


def restart_bound(shape, masks, posted, ready, queue=None):
    """Clocks strictly after the last sampled X through V, both policies.

    Assume every partial sum spills, no forwarding and no concurrency credit.
    Also cover a full bank of outstanding requests of each kind on reset.
    """
    m,k,n,d = shape
    if min(shape)<1 or d>k:
        raise ValueError('invalid dimensions')
    read,write,step = map(gap,masks)
    passes = (k+d-1)//d
    pairs = (m*n+1)//2
    beats = sum((width*m+7)//8 + (width*n+7)//8
                for width in (min(d,k-i) for i in range(0,k,d)))
    spills = pairs*(passes-1)
    cost = dict(inputs=beats*read, mesh=(k+passes*(m+n-2))*step,
                merges=pairs*passes, writes=pairs*passes*write,
                reloads=spills*read, publish=gap(ready))
    _,slots,delays,ack = posted
    cost['spill_returns'] = (slots+2*spills)*(max(delays)+gap(ack))
    if queue:
        slots,delays,ack = queue
        cost['panel_returns'] = (slots+beats)*(max(delays)+gap(ack))
        cost['install'] = beats
    return cost
