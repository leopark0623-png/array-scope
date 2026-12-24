"""Reconstruct a credit return channel from handshakes, without a scheduler."""
from collections import Counter

from .hold import need


def check_returns(case, events):
    """Audit memory credits independently of the receiver's two-slot budget."""
    need(case.feedback in (0,1) and case.depth>0, 'missing feedback mode')
    release_ops = (('admit',) if case.sharing.endswith('_buf') and not case.combined
                   else ('take','drop'))
    owners = set()
    available = case.depth
    due = 0
    stats = Counter()
    issue = release = sample = None
    blocked = ended = False
    t = 0
    for line in events:
        op,*args = line.split()
        need(not ended, 'trailing data')
        if sample is not None:
            need(op in ('reset','tick','tail'), 'misplaced balance')
        if op == 'end':
            need(not owners and not due and available==case.depth, 'outstanding debt')
            need(t and not (issue or release or blocked), 'partial edge')
            ended = True
        elif op == 'issue':
            need(not issue and len(args)==3, 'duplicate or malformed reservation')
            issue = tuple(map(int,args))
        elif op in release_ops:
            need(not release, 'duplicate release')
            release = tuple(map(int,args[:3]))
        elif line == 'wait queue':
            need(not blocked, 'duplicate queue wait')
            blocked = True
        elif op == 'balance':
            need(len(args)==4, 'malformed balance')
            sample = tuple(map(int,args))
        elif op in ('tick','reset','tail'):
            need(args==[str(t)] and sample is not None, f'missing credit sample at {t}')
            need((op=='reset')==(t in (case.first,case.second)), 'reset mismatch')
            need(op=='tick' or not (issue or blocked), 'inactive issuer')
            need(op!='reset' or not release, 'release on reset')
            if release:
                need(release in owners, 'unowned release')
                owners.remove(release)
                stats['releases'] += 1
            arrived = due + int(bool(release) and not case.feedback)
            due = int(bool(release) and case.feedback)
            available += arrived
            if blocked:
                need(not available and not issue, 'false queue stall')
                stats['hidden_wait'] += due
            if issue:
                need(available>0 and issue not in owners, 'invalid reservation')
                available -= 1
                owners.add(issue)
                stats['simultaneous'] += int(bool(release))
            need(sum(sample[:3])==case.depth, f'credit conservation at {t}')
            need(sample==(len(owners),available,due,arrived), f'credit timing at {t}')
            stats['reset_arrival'] += arrived * (op=='reset')
            stats['overlap'] += arrived * due
            stats['tail_arrival'] += arrived * (op=='tail')
            stats['arrivals'] += arrived
            issue = release = sample = None
            blocked = False
            t += 1
    need(ended and stats['releases']==stats['arrivals'], 'unfinished returns')
    return dict(stats)
