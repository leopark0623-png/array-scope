"""Check descriptor isolation from observed handshakes, without predicting dates."""
from verify.posted import spill_delay


def audit_setup(job, args, opts):
    a,b,d,budget,(read,_,_) = args
    mode,_,rest,depths = opts['replace']
    jobs = [(a,b),*rest]
    widths = [d,*depths]
    slots = opts['posted'][1] + (opts['queue'][0] if opts.get('queue') else 0)
    resets = set(opts['reset'])
    receipts = {r[0]:r[1] for r in job['returns']}
    tags = opts.get('tags')
    setup = opts.get('setup_port')
    reply_burst = opts.get('reply_burst')
    decisions = []
    pinned = None
    streak = 0
    last_read = False
    opportunities = 0
    live = {}
    release = 0
    held = None
    peak = 0
    delay = opts.get('fetch')
    _,_,latencies,ack = opts['posted']
    spills = {}
    serial = dropped = rank = 0
    slot = None
    active = -1
    owner = pending = panels = offset = accepted = lost = installs = 0
    events = job['events']
    if not events or len(events)!=job['cycles']:
        raise ValueError('full trace required')
    clocks = range(len(events))
    if 'arrivals' in job:
        clocks = [i for i,r in enumerate(job['coupled']) if r[19]]
        if len(clocks)!=len(events):
            raise ValueError('missing enabled clocks')
    for t,e in enumerate(events):
        op = e[0]
        if (op=='X') != (t in resets):
            raise ValueError(f'clock {t} reset priority')
        if op=='X':
            pinned = None
            streak = 0
            held = None
            release = 0
            lost += offset
            offset = 0
            owner += 1
            rank = 0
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
                winner = spill[1] if enabled and spill and spill[0]<=clocks[t] else None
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
            elif tags and (offset<16 or live):
                if op!='G' or len(e)!=11 or e[1]!=owner:
                    raise ValueError(f'clock {t} missing tag transaction')
                free = set(range(tags[0]))-live.keys()
                if held is None and free and offset<16 and t>=release:
                    held = min(free)
                send = int(held is not None and read[t%len(read)]=='1')
                due = sorted((r,i) for i,r in live.items() if r[0]<=t)
                enabled = ack[t%len(ack)]=='1'
                winner = min(((v,k) for k,v in spills.items() if v<=clocks[t]),default=None)
                if reply_burst and (winner or due):
                    spill = winner[1] if winner else -1
                    desc = due[0][1] if due else -1
                    if pinned is None:
                        choice = desc>=0 and (spill<0 or streak<reply_burst)
                        pinned = (choice,desc if choice else spill)
                    choice,tag = pinned
                    if (desc if choice else spill)!=tag:
                        raise ValueError(f'clock {t} unstable reply')
                    decisions.append([t,spill,desc,int(choice),int(enabled)])
                    if enabled:
                        streak = streak+1 if choice else 0
                        pinned = None
                    if choice:
                        winner = None
                if receipts.get(t)!=(winner[1] if enabled and winner else None):
                    raise ValueError(f'clock {t} spill priority')
                if setup is not None:
                    policy, service = setup
                    if spills:
                        raise ValueError(f'clock {t} undrained spill')
                    available = service[t%len(service)]=='1'
                    if policy=='rr':
                        choose_reply = held is None or (bool(due) and last_read)
                    else:
                        choose_reply = (opportunities%2 == int(policy=='fixed-r'))
                    send = int(available and not choose_reply and held is not None)
                    enabled = available and choose_reply
                    opportunities += available
                    if send or (enabled and due):
                        last_read = bool(send)
                request = [-1,-1,0] if held is None else [offset,held,send]
                if e[2:5]!=request:
                    raise ValueError(f'clock {t} tag offer or premature reuse')
                expected = [-1,0,-1,-1,0,0]
                if due:
                    (_,_,source,pos,payload),tag = due[0]
                    take = int(enabled and (winner is None or opts.get('dedicated',False)))
                    expected = [tag,take,source,pos,*payload]
                    if take:
                        del live[tag]
                        dropped += source!=owner
                if e[5:]!=expected:
                    raise ValueError(f'clock {t} tag response')
                if send:
                    payload = [rows,inner] if offset==0 else [cols,depth]
                    if offset==0 and opts.get('feedback'):
                        release = t+opts['feedback']
                    if offset==0 and (opts.get('defer') or opts.get('forecast')):
                        nominal = opts.get('forecast') or ack
                        def grant(start,mask):
                            return next(i for i in range(start,start+len(mask)) if mask[i%len(mask)]=='1')
                        left = grant(t+tags[1],nominal)
                        right = grant(grant(t+1,read)+tags[2],nominal)
                        if left==right:
                            right = grant(left+1,nominal)
                        release = max(i for i in range(t+1,right-tags[2]+1) if read[i%len(read)]=='1')
                    live[held] = (t+tags[1+offset//8],t,owner,offset,payload)
                    peak = max(peak,len(live))
                    offset += 8
                    accepted += 8
                    held = None
                if opts.get('feedback') and e[6] and offset==8:
                    release = t+1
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
        elif op in ('L','I','D','U','O','G'):
            raise ValueError(f'clock {t} unexpected setup operation')
        # A receipt cannot make its slot available on the same edge.
        if op in ('Q','D'):
            panels += e[5]-e[7]
        if op in ('W','R') and e[4]:
            pending += 1
            spills[serial] = clocks[t] + spill_delay(latencies,serial,owner,op,rank)
            serial += 1
        if op in ('R','W','Y','K') and e[4]:
            rank += 1
        if t in receipts:
            if receipts[t] not in spills or spills.pop(receipts[t])>clocks[t]:
                raise ValueError(f'clock {t} invalid spill receipt')
            pending -= 1
        if min(pending,panels)<0:
            raise ValueError(f'clock {t} unsolicited response')
    if tags and (live or peak!=job['fetch_peak'] or dropped!=job['stale_fetch']):
        raise ValueError('tag accounting')
    if slot or (delay and dropped!=job['stale_fetch']):
        raise ValueError('missing descriptor retirement')
    if pending or panels or active!=owner or events[-1][:2]!=['V',owner] or not events[-1][4]:
        raise ValueError('incomplete job')
    if (accepted,lost,installs)!=(job['descriptor_bytes'],job['aborted_bytes'],job['activations']):
        raise ValueError('descriptor accounting')
    if reply_burst:
        rows = job.get('reply_mux')
        if rows!=decisions or any(type(v) is not int for row in rows for v in row):
            raise ValueError('wrong reply arbitration')
    elif 'reply_mux' in job:
        raise ValueError('unexpected reply arbitration')
