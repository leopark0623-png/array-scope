"""Reconstruct a consumer's view without using the split-K scheduler."""


def publication(job, operands, resets, ready):
    """Observe staged words and require one complete, uncancelled publication."""
    events = job['events']
    if not events or len(events)!=job['cycles']:
        raise ValueError('full trace required')
    edges = set(resets)
    size = len(operands[0][0])*len(operands[0][1][0])
    staged = []
    generation = discarded = 0
    waiting = False
    receipts = {r[0]:r[1] for r in job['returns']}
    live = set()
    serial = 0
    commit = None
    for t,e in enumerate(events):
        if (e[0]=='X') != (t in edges):
            raise ValueError(f'clock {t} reset priority')
        if e[0]=='X':
            discarded += len(staged)*4
            staged.clear()
            generation += 1
            waiting = False
            continue
        if waiting and e[0]!='V':
            raise ValueError(f'clock {t} publication withdrawn')
        if e[0] in ('R','W') and e[4]:
            live.add(serial)
            serial += 1
        if t in receipts:
            if receipts[t] not in live or e[0]=='V':
                raise ValueError(f'clock {t} unexpected receipt')
            live.remove(receipts[t])
        if e[0]=='C':
            pos = len(staged)
            lanes = min(2,size-pos)
            if lanes<=0 or e[2:4]!=[pos,lanes*4]:
                raise ValueError(f'clock {t} output coverage')
            # Check the offered payload even while the staging port is stalled.
            a,b = operands[generation]
            values = [0,0]
            for i in range(lanes):
                row,col = divmod(pos+i,len(b[0]))
                values[i] = sum(a[row][k]*b[k][col] for k in range(len(b)))
            if e[5:]!=values:
                raise ValueError(f'clock {t} wrong output payload')
            if e[4]:
                staged.extend(values[:lanes])
        if e[0]=='V':
            if len(staged)!=size or live:
                raise ValueError(f'clock {t} premature publication')
            take = int(ready[t%len(ready)])
            if e!=['V',generation,0,4*size,take,0,0]:
                raise ValueError(f'clock {t} publication handshake')
            waiting = not take
            if take:
                if t+1!=len(events):
                    raise ValueError(f'clock {t} activity after publication')
                commit = [generation,t]
    if not commit or job['commit']!=commit or staged!=job['c']:
        raise ValueError('missing or inconsistent publication')
    if job['discarded_bytes']!=discarded or job['bytes']['C']!=discarded+4*size:
        raise ValueError('staging byte accounting')
    return commit
