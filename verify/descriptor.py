"""Check descriptor isolation from observed handshakes, without predicting dates."""


def audit_setup(job, args, opts):
    a,b,d,budget,(read,_,_) = args
    mode,_,rest,depths = opts['replace']
    jobs = [(a,b),*rest]
    widths = [d,*depths]
    slots = opts['posted'][1] + (opts['queue'][0] if opts.get('queue') else 0)
    resets = set(opts['reset'])
    receipts = {r[0]:r[1] for r in job['returns']}
    delay = opts.get('fetch')
    _,_,latencies,ack = opts['posted']
    spills = {}
    serial = dropped = 0
    slot = None
    active = -1
    owner = pending = panels = offset = accepted = lost = installs = 0
    events = job['events']
    if not events or len(events)!=job['cycles']:
        raise ValueError('full trace required')
    for t,e in enumerate(events):
        op = e[0]
        if (op=='X') != (t in resets):
            raise ValueError(f'clock {t} reset priority')
        if op=='X':
            lost += offset
            offset = 0
            owner += 1
            continue
        if owner!=active:
            left,right = jobs[owner]
            rows,inner,cols,depth = len(left),len(right),len(right[0]),widths[owner]
            if slot:
                source,position,due,payload = slot
                stale = source!=owner
                valid = t>=due
                enabled = ack[t%len(ack)]=='1'
                spill = min((date,tag) for tag,date in spills.items()) if spills else None
                winner = spill[1] if enabled and spill and spill[0]<=t else None
                if receipts.get(t)!=winner:
                    raise ValueError(f'clock {t} spill priority')
                take = int(valid and enabled and winner is None)
                data = payload if valid else [0,0]
                if e!=['O' if stale else 'U',source,position,8,take,*data]:
                    raise ValueError(f'clock {t} descriptor response')
                if take:
                    dropped += stale
                    slot = None
            elif panels:
                if op!='D' or e[3] or e[5] or e[8]!=-1:
                    raise ValueError(f'clock {t} panel drain required')
            elif pending and mode=='drain':
                if op!='Z':
                    raise ValueError(f'clock {t} spill drain required')
            elif offset<16:
                pair = [rows,inner] if not offset else [cols,depth]
                take = int(read[t%len(read)])
                fields = [0,0] if delay else pair
                if e!=['L',owner,offset,8,take,*fields]:
                    raise ValueError(f'clock {t} descriptor transfer')
                if take and delay:
                    slot = owner,offset,t+delay,pair
                offset += 8*take
                accepted += 8*take
            else:
                copies = 2 if opts.get('refill')=='ping' and depth<inner else 1
                space = 8*slots + copies*depth*(rows+cols)
                kept = min(rows*cols,(budget-space)//4) if depth<inner else 0
                if kept<rows*cols:
                    kept -= kept%2
                if e!=['I',owner,active,0,1,kept,space+4*kept]:
                    raise ValueError(f'clock {t} layout activation')
                active = owner
                offset = 0
                installs += 1
        elif op in ('L','I','D','U','O'):
            raise ValueError(f'clock {t} unexpected setup operation')
        # A receipt cannot make its slot available on the same edge.
        if op in ('Q','D'):
            panels += e[5]-e[7]
        if op in ('W','R') and e[4]:
            pending += 1
            spills[serial] = t + latencies[serial%len(latencies)]
            serial += 1
        if t in receipts:
            if receipts[t] not in spills or spills.pop(receipts[t])>t:
                raise ValueError(f'clock {t} invalid spill receipt')
            pending -= 1
        if min(pending,panels)<0:
            raise ValueError(f'clock {t} unsolicited response')
    if slot or (delay and dropped!=job['stale_fetch']):
        raise ValueError('missing descriptor retirement')
    if pending or panels or active!=owner or events[-1][:2]!=['V',owner] or not events[-1][4]:
        raise ValueError('incomplete job')
    if (accepted,lost,installs)!=(job['descriptor_bytes'],job['aborted_bytes'],job['activations']):
        raise ValueError('descriptor accounting')
