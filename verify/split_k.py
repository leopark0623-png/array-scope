"""Audit split-K with direct prefix dots and periodic grant calendars."""
from bisect import bisect_left
import json
from pathlib import Path
import subprocess
from verify.posted import JobDelays, LogicalDelays

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'build/split-k'


def schedule(reset):
    if isinstance(reset,int):
        return () if reset==-1 else schedule((reset,))
    edges = tuple(reset)
    if (len(edges)>256 or any(type(t) is not int or not 0<=t<=100000000 for t in edges)
            or any(x>=y for x,y in zip(edges,edges[1:]))):
        raise ValueError('invalid reset schedule')
    return edges


def workloads(a, b, edges, posted, replace):
    if posted and isinstance(posted[2],JobDelays) and len(posted[2].rows)!=len(edges)+1:
        raise ValueError('expected one write/read delay pair per job')
    if replace is None:
        return [(a,b)]
    policy, mask, rest = replace[:3]
    if (not posted or policy not in ('drain','overlap') or len(rest)!=len(edges)
            or len(mask)>32 or '1' not in mask or set(mask)-set('01')):
        raise ValueError('invalid replacement schedule')
    jobs = [(a,b), *rest]
    if len(replace) not in (3,4) or (len(replace)==4 and len(replace[3])!=len(edges)):
        raise ValueError('expected one depth per replacement')
    for left,right in jobs:
        if (not left or not right or not right[0] or
                (len(replace)==3 and (len(left),len(right),len(right[0]))!=(len(a),len(b),len(b[0]))) or
                any(len(row)!=len(right) for row in left) or
                any(len(row)!=len(right[0]) for row in right) or
                any(type(x) is not int or not -128<=x<=127
                    for matrix in (left,right) for row in matrix for x in row)):
            raise ValueError('expected compatible signed byte operands')
    return jobs


def dimensions(jobs, depth, replace):
    depths = [depth,*replace[3]] if replace and len(replace)==4 else [depth]*len(jobs)
    for (left,right),d in zip(jobs,depths):
        m,k,n = len(left),len(right),len(right[0])
        if not (m<=16 and k<=4096 and n<=16 and type(d) is int and 1<=d<=min(128,k)):
            raise ValueError('invalid job dimensions')
        yield m,k,n,d


def run(a, b, depth, budget, masks=('1', '1', '1'), reset=-1, trace=True, binary=BINARY, refill=None, queue=None, spill=None, posted=None, lane=None, replace=None, descriptor=False, fetch=None, tags=None, defer=False, forecast=None, feedback=None, setup_port=None, observe=False, capture=None, return_buffer=None, capture_errors=False, reserve=None, dedicated=False, reply_burst=None, reader_tags=2, recovery="eager", guard_until=None, allow_edge=None, sink_bits=None, keep_head=False, keep_slots=False, service=None, peer=None):
    shape = (len(a), len(b), len(b[0]))
    edges = schedule(reset)
    clocks = ','.join(map(str,edges)) or '-1'
    tokens = [*shape, depth, budget, *masks, clocks, int(trace)]
    jobs = workloads(a,b,edges,posted,replace)
    reshape = replace and len(replace)==4
    for i,(pair,dims) in enumerate(zip(jobs,dimensions(jobs,depth,replace))):
        if reshape and i:
            tokens.extend(dims)
        tokens.extend(x for matrix in pair for row in matrix for x in row)
    args = [binary] + (['--refill',refill] if refill else [])
    if queue:
        slots, delays, ready = queue
        args += ['--queue',str(slots),','.join(map(str,delays)),ready]
    if spill:
        policy, latency, ack = spill
        args += ['--spill',policy,','.join(map(str,latency)),ack]
    if posted:
        policy, slots, latency, ack = posted
        spec = latency.encode() if isinstance(latency,(JobDelays,LogicalDelays)) else ','.join(map(str,latency))
        args += ['--posted',policy,str(slots),spec,ack]
    if lane is not None:
        args += ['--lane',lane]
    if replace is not None:
        args += ['--reshape' if reshape else '--replace',*replace[:2]]
    if descriptor:
        args.append('--descriptor')
    if fetch is not None:
        args.extend(['--fetch',str(fetch)])
    if tags is not None:
        args.extend(['--tags',*map(str,tags)])
    if defer:
        args.append("--defer")
    if forecast is not None:
        args.extend(['--forecast',forecast])
    if feedback is not None:
        args.extend(['--feedback',str(feedback)])
    if setup_port is not None:
        args.extend(['--setup-port', *setup_port])
    if dedicated:
        args.append('--dedicated-replies')
    if reply_burst is not None:
        args.extend(['--reply-burst',str(reply_burst)])
    if reserve is not None:
        args.extend(['--reserve',reserve])
    if return_buffer is not None:
        args.extend(['--return-buffer',str(return_buffer)])
    if type(reader_tags) is not int:
        raise ValueError('expected an integer tag count')
    if reader_tags!=2:
        args.extend(['--reader-tags',str(reader_tags)])
    if recovery!='eager':
        args.extend(['--recovery',recovery])
    if allow_edge is not None:
        if guard_until is not None or type(allow_edge) is not int:
            raise ValueError('expected one guard intervention')
        args.extend(['--allow-edge',str(allow_edge)])
    if guard_until is not None:
        if type(guard_until) is not int:
            raise ValueError('expected an integer guard cutoff')
        args.extend(['--guard-until',str(guard_until)])
    if sink_bits is not None:
        if type(sink_bits) is not int or sink_bits not in (8,16,32):
            raise ValueError('invalid sink width')
        args.extend(['--sink-bits',str(sink_bits)])
    if type(keep_head) is not bool or (keep_head and sink_bits is None):
        raise ValueError('keep_head requires a sink width')
    if keep_head:
        args.append('--keep-head')
    if type(keep_slots) is not bool or (keep_slots and not keep_head):
        raise ValueError('keep_slots requires keep_head')
    if keep_slots:
        args.append('--keep-slots')
    if service is not None:
        from verify.trace_reader import validate_service
        validate_service(service)
        if capture is None:
            raise ValueError('service requires coupled capture')
        args.extend(['--service', *service])
    if peer is not None:
        from verify.two_clients import validate
        validate(peer)
        if service is None:
            raise ValueError('peer requires service')
        if len(peer)>=9:
            args.extend(['--peer-order',peer[7],','.join(map(str,peer[8]))])
        if len(peer)>=7:
            flag = '--peer-buffered-window' if len(peer)==10 else '--peer-window'
            args.extend([flag, str(peer[5]), peer[6]])
        args.extend(['--peer', *map(str, peer[:5])])
    if observe=='data':
        args.append("--observe-data")
    elif observe=='reset':
        args.append("--observe-reset")
    elif observe is True:
        args.append("--observe")
    elif observe is not False:
        raise ValueError('unknown probe mode')
    if capture is not None:
        tokens = [*capture,*tokens]
    raw = subprocess.check_output(args, input=' '.join(map(str, tokens)), text=True, timeout=30,
                                  stderr=subprocess.PIPE if capture_errors else None)
    return json.loads(raw)


def expected(a, b, depth, budget, masks=('1', '1', '1'), reset=-1, trace=True, refill=None, queue=None, spill=None, posted=None, lane=None, replace=None, descriptor=False, fetch=None, tags=None, defer=False, forecast=None, feedback=None, setup_port=None, enabled=None, credits=None, dedicated=False, reply_burst=None):
    edges = schedule(reset)
    jobs = workloads(a,b,edges,posted,replace)
    if descriptor and (not replace or len(replace)!=4):
        raise ValueError('descriptor needs reshape records')
    if fetch is not None and (not descriptor or type(fetch) is not int or not 1<=fetch<=64):
        raise ValueError('invalid descriptor delay')
    from verify.tagged import validate_policy
    validate_policy(tags,defer,forecast,feedback)
    if reply_burst is not None and (type(reply_burst) is not int or reply_burst not in (1,2)
                                    or not tags or dedicated or setup_port is not None):
        raise ValueError('expected reply burst 1 or 2 with tags and one ordinary reply port')
    if type(dedicated) is not bool or (dedicated and (not tags or setup_port is not None)):
        raise ValueError('dedicated replies require tags without a shared setup port')
    if setup_port is not None:
        from verify.setup_port import validate_port, SharedBookings
        validate_port(setup_port, tags, replace, defer, forecast)
    if tags is not None:
        from verify.tagged import validate, Bookings
        validate(tags,descriptor,fetch)
        bank = (Bookings(tags,defer,forecast,feedback,dedicated,reply_burst) if setup_port is None
                else SharedBookings(tags, setup_port, feedback))
    blocked = frozenset(edges)

    def next_reset(t):
        i = bisect_left(edges,t)
        return edges[i] if i<len(edges) else float('inf')

    if queue:
        from verify.panel_queue import transfers
    if lane is not None and (lane not in ('panel','spill','rr','rr-all') or not queue or
                             not posted or queue[-1]!=posted[-1] or spill):
        raise ValueError('invalid shared lane')
    if posted:
        from verify.posted import Calendar
        port = Calendar(posted, edges, trace, lane, enabled, credits)
    layouts = []
    for m,k,n,d in dimensions(jobs,depth,replace):
        space = d*(m+n)*(2 if refill=='ping' and k>d else 1)
        space += 8*((queue[0] if queue else 0)+(port.slots if posted else 0))
        if space>budget:
            raise ValueError('insufficient scratch')
        kept = 0
        pairs = range(0,m*n,2)
        if k>d:
            for j in pairs:
                width = min(m*n-j,2)
                if space + width*4 > budget:
                    break
                space += width*4
                kept += width
        layouts.append((m,k,n,d,space,kept,pairs))

    # No PE state, spilled data or sign decoding in the reference.
    def dot(end):
        return [sum(x*y for x, y in zip(row[:end], col)) for row in a for col in columns]

    def commands():
        previous = []
        for start in range(0, k, depth):
            end = min(start+depth, k)
            size = end-start
            if queue and not start:
                yield 'Q', 0, size, size, 0, 0
            elif not start or not refill:
                for op, length in [('A', size*m), ('B', size*n)]:
                    for index in range(0, length, 8):
                        yield op, start, index, min(length-index, 8), 0, 0
            if refill and end<k:
                yield ('Q' if queue else 'P'), (end if queue else start), size, min(depth,k-end), 0, 0
            else:
                for step in range(size + m + n - 2):
                    yield 'T', start, step, 0, 0, 0
            merged = dot(end)+[0] if trace else [0]*(m*n+1)
            for j in pairs:
                width = min(m*n-j, 2)
                if start and j >= kept:
                    yield 'R', start, j, 4*width, *previous[j:j+2]
                yield 'M', start, j, width, *merged[j:j+2]
                if end == k or j >= kept:
                    yield 'C' if end == k else 'W', start, j, 4*width, *merged[j:j+2]
            previous = merged

    read, write, enable = masks
    ready = dict(A=read, B=read, R=read, W=write, C=write, T=enable, M='1')
    delays = {op: [(s+s).index('1', i)-i for i in range(len(s))] for op, s in ready.items()}
    events = []
    now = waits = resets = 0
    # A response calendar independent of the C++ backing memory and tick loop.
    stale = -1
    sequence = 0
    if spill:
        policy, latency, ack = spill
        phase = [(ack+ack).index('1', i)-i for i in range(len(ack))]

    def completion(t):
        return t + phase[t % len(ack)]

    def barrier():
        # The response date already excludes every reset. Emit the prefix
        # before the next interruption and restart the command stream on X.
        nonlocal now, waits, resets
        if now > stale:
            return False
        stop = min(stale,next_reset(now))
        if trace:
            events.extend(['F', *aborted, 0, 0, 0] for _ in range(now,stop))
            events.append(['F', *aborted, 1, 0, 0] if stop==stale else ['X',0,0,0,1,0,0])
        waits += stop-now
        now = stop+1
        resets += int(stop<stale)
        return stop<stale

    def drain_posted():
        nonlocal now, waits, resets
        port.before(now)
        while port.due and now not in blocked:
            if trace:
                events.append(['Z',0,0,0,0,0,len(port.due)])
            now += 1
            waits += 1
            port.before(now)
        if not port.due:
            return False
        if trace:
            events.append(['X',0,0,0,1,0,0])
        now += 1
        resets += 1
        return True

    outstanding = None
    dropped = 0

    def deliver(stale):
        # Find the first enabled slot not already allocated by the spill
        # calendar. A reset clips this search without deleting the request.
        nonlocal now, waits, resets, outstanding, dropped
        source,pos,due,x,y = outstanding
        pulse = next_reset(now)
        candidate = max(now,due)
        while candidate<pulse:
            candidate += port.phase[candidate%len(port.phase)]
            if candidate>=pulse:
                break
            port.before(candidate+1)
            if port.lane<=candidate:
                break
            candidate += 1
        stop = min(candidate,pulse)
        waits += stop-now
        if trace:
            events.extend(['O' if stale else 'U',source,pos,8,int(t==candidate),
                           x if t>=due else 0,y if t>=due else 0]
                          for t in range(now,stop+int(stop<pulse)))
        now = stop+1
        if stop==pulse:
            if trace:
                events.append(['X',0,0,0,1,0,0])
            resets += 1
            return False
        dropped += stale
        outstanding = None
        return True

    active = -1
    transferred = activated = 0
    traffic = dict.fromkeys('ABRWC', 0)
    while True:
        if spill and policy=='drain' and barrier():
            continue
        if outstanding and not deliver(True):
            continue
        if replace and replace[0]=='drain' and drain_posted():
            continue
        # Select by absolute reset history, including pulses inside a drain.
        owner = bisect_left(edges,now) if replace else 0
        a,b = jobs[owner]
        m,k,n,depth,space,kept,pairs = layouts[owner]
        if tags is not None:
            pulse = next_reset(now)
            now = bank.plan(now,pulse,owner,(m,k,n,depth),read,port,events,trace)
            if now==pulse:
                if trace:
                    events.append(['X',0,0,0,1,0,0])
                resets += 1
                now += 1
                continue
            now += 1  # activation
        elif fetch is not None:
            for pos,x,y in ((0,m,k),(8,n,depth)):
                grant = now + delays['A'][now%len(read)]
                pulse = next_reset(now)
                stop = min(grant,pulse)
                waits += stop-now
                if trace:
                    events.extend(['L',owner,pos,8,int(t==grant),0,0]
                                  for t in range(now,stop+int(stop<pulse)))
                now = stop+1
                if stop==pulse:
                    if trace:
                        events.append(['X',0,0,0,1,0,0])
                    resets += 1
                    break
                transferred += 8
                outstanding = owner,pos,grant+fetch,x,y
                if not deliver(False):
                    break
            if resets!=owner:
                continue
            if now in blocked:
                if trace:
                    events.append(['X',0,0,0,1,0,0])
                now += 1
                resets += 1
                continue
            now += 1
        elif descriptor:
            # Compute both grant dates before clipping the interval at X.
            first = now + delays['A'][now % len(read)]
            second = first+1 + delays['A'][(first+1) % len(read)]
            pulse = next_reset(now)
            stop = min(second+1,pulse)
            grants = int(first < pulse) + int(second < pulse)
            transferred += 8*grants
            waits += stop-now-grants
            if trace:
                for tick in range(now,stop):
                    pos,x,y = (0,m,k) if tick<=first else (8,n,depth)
                    events.append(['L',owner,pos,8,int(tick in (first,second)),x,y])
            now = stop+1
            if stop == pulse:
                if trace:
                    events.append(['X',0,0,0,1,0,0])
                resets += 1
                continue
        if descriptor:
            if trace:
                events.append(['I',owner,active,0,1,kept,space])
            active = owner
            activated += 1
        columns = list(zip(*b))
        for op, base, pos, amount, x, y in commands():
            if op=='Q':
                interrupted = False
                for event,side in transfers(a,b,base,amount,pos,masks,refill,queue,now,blocked,
                                           port.reserve if lane else None):
                    now += 1
                    if trace:
                        events.append(event)
                    if event[0]=='X':
                        interrupted = True
                        resets += 1
                        continue
                    if event[7]:
                        traffic[side] += len(event[10])
                    if not (event[3] or event[5] or event[7] or event[8]>=0):
                        waits += 1
                if interrupted:
                    break
                continue
            if op=='P':
                for event in window(m, n, base, pos, amount, refill, masks, now):
                    if now in blocked:
                        if trace:
                            events.append(['X',0,0,0,1,0,0])
                        now += 1
                        resets += 1
                        break
                    if trace:
                        events.append(event)
                    if event[-1]=='take':
                        traffic[event[3]] += event[5]
                    elif not event[6]:
                        waits += 1
                    now += 1
                else:
                    continue
                break
            asynchronous = posted and op in ('W','R')
            if asynchronous:
                # Derive rank from layout, independently of hits and timing.
                # Outer passes have one operation per spilled pair, interior
                # passes have a reload followed by a write.
                group = (pos-kept)//2
                groups = (m*n-kept+1)//2
                rank = group
                if base:
                    rank += (2*(base//depth)-1)*groups
                    if base+depth < k:
                        rank += group + int(op=='W')
                if posted[0] == 'alternate':
                    pos += 256 * (resets % 2)
                port.before(now)
                src = port.source(pos,now)
                if op=='R' and src and now not in blocked:
                    port.consume(src,pos)
                    if trace:
                        events.append([src,base,pos,amount,1,x,y])
                    now += 1
                    continue
                payload = (x,y)
                if op=='R':
                    x = y = 0
                while now not in blocked:
                    reason = port.reason(op,pos,now)
                    if not reason:
                        break
                    if trace:
                        events.append(['H',base,pos,amount,0,reason,len(port.due)])
                    waits += 1
                    now += 1
            delayed = spill and op in ('W','R')
            if delayed:
                if barrier():
                    break
                data = (x,y) if op=='R' else (0,0)
                if op=='R':
                    x = y = 0
            table = delays[op]
            grant = now + table[now % len(table)]
            reset = next_reset(now)
            restart = reset <= grant
            stop = reset if restart else grant
            waits += stop-now
            if trace:
                events.extend([op, base, pos, amount, 0, x, y] for _ in range(stop-now))
                events.append(['X', 0, 0, 0, 1, 0, 0] if restart else [op, base, pos, amount, 1, x, y])
            now = stop+1
            if restart:
                resets += 1
                break
            if op in traffic:
                traffic[op] += amount
            if asynchronous:
                tag = port.grant(grant,op,pos,*payload,rank=rank,width=amount)
                if op=='R':
                    while now not in blocked:
                        if trace:
                            events.append(['J',base,pos,amount,0,tag,0])
                        now += 1
                        port.before(now)
                        if tag in port.completed:
                            break
                        waits += 1
                    else:
                        if trace:
                            events.append(['X',0,0,0,1,0,0])
                        resets += 1
                        now += 1
                        break
            if delayed:
                due = grant + latency[sequence % len(latency)]
                sequence += 1
                end = completion(due)
                reset = next_reset(now)
                cancelled = reset <= end
                stop = reset if cancelled else end
                waits += stop-now
                if trace:
                    events.extend(['S',base,pos,amount,0,0,0] for _ in range(now,stop))
                    events.append(['X',0,0,0,1,0,0] if cancelled else
                                  ['S',base,pos,amount,1,*data])
                now = stop+1
                if cancelled:
                    aborted = (base,pos,amount)
                    stale = completion(max(now,due))
                    while stale in blocked:
                        stale = completion(stale+1)
                    resets += 1
                    break
        else:
            if posted and drain_posted():
                continue
            if replace:
                mask = replace[1]
                phase = now % len(mask)
                accept = now + (mask+mask).index('1',phase)-phase
                stop = min(accept,next_reset(now))
                waits += stop-now
                if trace:
                    events.extend(['V',owner,0,4*m*n,0,0,0] for _ in range(stop-now))
                    events.append(['X',0,0,0,1,0,0] if stop in blocked
                                  else ['V',owner,0,4*m*n,1,0,0])
                now = stop+1
                if stop in blocked:
                    resets += 1
                    continue
            break
    extra = dict(stale_completion=stale) if spill else {}
    if replace:
        if len(replace)==4:
            extra.update(peak_scratch=max(x[4] for x in layouts),
                         staging=max(4*x[0]*x[2] for x in layouts))
        extra.update(commit=[owner,now-1],discarded_bytes=traffic['C']-4*m*n)
    if tags is not None:
        extra.update(stale_fetch=bank.dropped,fetch_peak=bank.peak)
        if setup_port is not None:
            extra['setup_port'] = bank.stats
        transferred = bank.count*8
        waits += bank.waits
    if fetch is not None:
        extra.update(stale_fetch=dropped)
    if descriptor:
        extra.update(descriptor_bytes=transferred, activations=activated,
                     aborted_bytes=transferred-16*activated)
    if posted:
        extra.update(port.report())
    return dict(**extra, c=dot(k), cycles=now, waits=waits, resets=resets, events=events,
                bytes=traffic, scratch=space, kept=kept)


def compare(actual, reference):
    for tick, (left, right) in enumerate(zip(actual['events'], reference['events'])):
        if left != right:
            raise ValueError(f'clock {tick} got {left}, expected {right}')
    if len(actual['events']) != len(reference['events']):
        raise ValueError('trace length mismatch')
    for key, value in reference.items():
        if actual[key] != value:
            raise ValueError(f'{key} differs')


def window(m, n, base, depth, tail, mode, masks, clock):
    """Consume physical bytes on the edges that inject them into the mesh."""
    from collections import deque
    read, _, enable = masks
    pending = deque()
    for side in ('AB' if mode=='a-first' else 'BA'):
        length = tail*(m if side=='A' else n)
        for pos in range(0,length,8):
            pending.append((side,pos,min(8,length-pos)))
    used = {'A':set(), 'B':set()}
    steps = depth+m+n-2
    step = 0
    while pending or step<steps:
        advance = step<steps and enable[clock%len(enable)]=='1'
        ingress = {'A':[], 'B':[]}
        if advance:
            for row in range(m):
                if 0<=step-row<depth:
                    ingress['A'].append(row*depth+step-row)
            for col in range(n):
                if 0<=step-col<depth:
                    ingress['B'].append((step-col)*n+col)
        side, pos, count = pending[0] if pending else ('-',0,0)
        if not pending:
            state = 'done'
        elif mode!='ping' and not used[side].issuperset(range(pos,pos+count)):
            state = 'live'
        elif mode=='shared' and ingress[side]:
            state = 'port'
        elif read[clock%len(read)]=='0':
            state = 'wait'
        else:
            state = 'take'
            pending.popleft()
        yield ['P',base,step,side,pos,count,int(advance),state]
        for key in used:
            used[key].update(ingress[key])
        clock += 1
        step += int(advance)
