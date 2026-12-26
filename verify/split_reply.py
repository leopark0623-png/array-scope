"""Recover read reservations and write completions from interface events."""
from verify.diagnose import require, integers


def audit_split(job,depth,slots,enabled,*,bounded=False):
    # Track ownership by physical ID, independently of the DUT's table.
    allocated = {}
    kind = {}
    address = {}
    returns = {t:tag for t,tag,*_ in job['returns']}
    require(len(returns)==len(job['returns']),'multiple retirements')
    for t,e in enumerate(job['events']):
        reads = sum(k=='R' for k in allocated.values())
        if e[0]=='R':
            require(reads<depth,f'clock {t} no free read credit')
        if e[0]=='H' and e[5]==4:
            require(reads==depth and e[6]==len(allocated)<slots,
                    f'clock {t} wrong read wait')
        if t in returns:
            require(e[0]!='X' and returns[t] in allocated,f'clock {t} invalid retirement')
            del allocated[returns[t]]
        if e[0] in ('W','R') and e[4]:
            tag = len(kind)
            address[tag] = e[2]
            allocated[tag] = kind[tag] = e[0]
        require(len(allocated)<=slots,'request table overflow')
    require(not allocated and len(kind)==job['completed'],'incomplete requests')

    # Sweep half-open intervals. For simultaneous arrivals and retirements,
    # both deltas apply before the post-edge observation.
    n = job['publication_clocks']
    states = job.get('reply_state')
    require(isinstance(states,list) and len(states)==n,'missing reply state')
    arrival = dict(job['arrivals'])
    retire = {enabled[t]:(tag,t) for t,tag in returns.items()}
    waiting = {}
    passed = set()
    for wall,row in enumerate(states):
        if wall in arrival:
            tag = arrival[wall]
            require(tag in kind and tag not in waiting,'bad arrival ID')
            waiting[tag] = kind[tag]
        if wall in retire:
            tag,local = retire[wall]
            require(tag in waiting,f'clock {wall} retirement before arrival')
            order = list(waiting)
            older = order[:order.index(tag)]
            if older:
                event = job['events'][local]
                require(bounded and kind[tag]=='R' and event[0]=='J' and event[5]==tag
                        and all(kind[w]=='W' and address[w]!=address[tag] for w in older),
                        f'clock {wall} changed reply order')
                require(passed.isdisjoint(older),f'clock {wall} repeated bypass')
                passed.update(older)
            passed.discard(tag)
            del waiting[tag]
        queue = [tag for tag,k in waiting.items() if k=='R']
        want = [len(waiting)-len(queue),len(queue),queue[0] if queue else -1]
        require(integers(row) and row==want and len(queue)<=depth,
                f'clock {wall} wrong reply state')
    require(not waiting,'unconsumed replies')
