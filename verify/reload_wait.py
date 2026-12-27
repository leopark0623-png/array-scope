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
