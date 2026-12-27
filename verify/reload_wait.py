"""Audit serialized reads on the posted lane after descriptor installation."""
from verify.diagnose import require, integers
from verify.posted import JobDelays, LogicalDelays
from verify.recovery_history import history


def explain(job, delays, mask):
    """Return [tag, issue, due, first open, reply] for each external read.

    Scope: no reset during a read, no reserved panel edges or split queues
    during the read window. Order due requests by (due edge, physical ID).
    """
    require(isinstance(mask,str) and '1' in mask and set(mask)<=set('01'),'bad return mask')
    require(isinstance(delays,(LogicalDelays,JobDelays)),'need policy-independent delays')
    spans = {tag:(start,end) for start,end,_,_,tag in history(job)}
    events = job['events']
    replies = {r[0]:r[1] for r in job['returns']}
    rank = generation = 0
    due = []
    rows = []
    for t,e in enumerate(events):
        op = e[0]
        if op=='X':
            rank = 0
            generation += 1
            continue
        if op not in ('K','Y','R','W') or not e[4]:
            continue
        if isinstance(delays,LogicalDelays):
            delay = delays.values[rank % len(delays.values)]
        else:
            require(generation<len(delays.rows),'missing job delay')
            delay = delays.rows[generation][op!='W']
        rank += 1
        if op in ('K','Y'):
            continue
        tag = len(due)
        start,end = spans[tag]
        due.append(t+delay)
        require(start==t and end>=due[tag] and mask[end%len(mask)]=='1',
                f'invalid response for tag {tag}')
        if op=='W':
            continue
        for edge in range(t+1,end+1):
            wait = events[edge]
            require(integers(wait[1:]) and wait[:6]==['J',e[1],e[2],e[3],0,tag],f'bad read wait at {edge}')
        first = next(edge for edge in range(due[tag],end+1) if mask[edge%len(mask)]=='1')
        # Every earlier opportunity must serve a higher priority request.
        # Include closed clocks following an occupied opening in its penalty.
        for edge in range(first,end+1):
            if mask[edge%len(mask)]=='0':
                continue
            blocking = replies.get(edge)
            require(blocking is not None and blocking<=tag and
                    (due[blocking],blocking)==min((d,i) for i,d in enumerate(due)
                                                if spans[i][1]>=edge),
                    f'unexplained return slot at {edge}')
        rows.append([tag,t,due[tag],first,end])
    require(sum(r[4]-r[1] for r in rows)==sum(e[0]=='J' for e in events),
            'unattributed read waits')
    return rows

def interrupted(job, delays, mask, burst=None):
    """Audit reads across resets on one shared, tagged, work-conserving lane.

    Job delays, unpaused clocks, no panel reservations. The foreground
    belongs to the current job until reset. An old tag still owns a slot.
    """
    require(isinstance(delays,JobDelays) and len(delays.rows)==job['resets']+1,
            'one delay pair per job required')
    require(isinstance(mask,str) and '1' in mask and set(mask)<=set('01'),'bad mask')
    require(burst is None or type(burst) is int and burst in (1,2),'bad burst')
    events = job['events']
    samples = job.get('read_state')
    require(isinstance(samples,list) and len(samples)==len(events),'missing register sample')
    spans = history(job)
    receipts = {r[0]:r for r in job['returns']}
    pending = {}
    last = [-1,0,0]
    serial = owner = consecutive = 0
    locked = None
    # One symbol per wall clock, independent of how many reads overlap.
    timeline,occupancy,bookings = [],[],[]
    for t,e in enumerate(events):
        op = e[0]
        reads = [k for k,(_,gen,cmd) in pending.items() if cmd[0]=='R']
        active = [k for k in reads if pending[k][1]==owner]
        require(len(active)<=1,'two blocking reads')
        require(integers(samples[t]) and samples[t]==[t,int(bool(active)),*last],
                f'read register mismatch at edge {t}')
        occupancy.append(len(reads))
        if op=='X':
            owner += 1
            consecutive,locked = 0,None
            timeline.append('X' if reads else '.')
            continue
        if active:
            tag = active[0]
            cmd = pending[tag][2]
            require(integers(e[1:]) and e==['J',*cmd[1:4],0,tag,0],f'lost wait at {t}')
            timeline.append('J' if owner==job['resets'] else 'D')
        else:
            require(op!='J',f'orphan wait at {t}')
            timeline.append(('Z' if op=='Z' else 'S') if reads else '.')

        # Reconstruct the winning source before looking at recorded grants.
        ready = mask[t%len(mask)]=='1'
        due = min(((d,k) for k,(d,_,_) in pending.items() if d<=t), default=None)
        desc = op=='G' and e[5]>=0
        if op!='G':
            consecutive,locked = 0,None
        if locked is None and (desc or due):
            locked = desc and (not due or burst is not None and consecutive<burst)
        take = ready and locked is True
        if op=='G':
            require(e[6]==int(take),f'descriptor grant at {t}')
        if take and due and pending[due[1]][2][0]=='R':
            bookings.append([t,due[1]])
        winner = due[1] if ready and due and not take else None
        receipt = receipts.get(t)
        require((receipt[1] if receipt else None)==winner,f'wrong lane owner at {t}')
        if winner is not None:
            _,gen,cmd = pending.pop(winner)
            if gen==owner and cmd[0]=='R':
                last = [winner,*receipt[5:7]]
        if ready and locked is not None:
            consecutive = consecutive+1 if take else 0
            locked = None
        elif burst is None:
            locked = None
        if op in ('R','W') and e[4]:
            pending[serial] = (t+delays.rows[owner][op=='R'],owner,e)
            serial += 1
    require(not pending,'unreturned tag')
    intervals = sorted([tag,start,end,gen,finish] for start,end,gen,finish,tag in spans
                       if events[start][0]=='R')
    total = sum(end-start for _,start,end,_,_ in intervals)
    union = sum(n>0 for n in occupancy)
    require(total==sum(occupancy) and union==len(events)-timeline.count('.'),
            'inconsistent read intervals')
    return dict(reads=intervals,slots=total,union=union,peak=max(occupancy),
                timeline=''.join(timeline),bookings=bookings)
