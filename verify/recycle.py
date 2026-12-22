"""Replay accepted reads into a fixed byte pool. Check either renaming or explicit moves."""
from itertools import groupby
from .edges import require
from .banking import response_config


def check(run):
    """Independently reconstruct every lane from the bus and last observed uses."""
    d, depth, space = run['size'], run['k'], run['stage']
    require(run['cache'] == 2 and run['order'] == 'snake', 'unsupported layout')
    size = d * depth
    banking = run.get('banking')
    channel = response_config(run)
    span = banking['slot_bytes'] if banking else size
    pool = [None] * (2*span + space)
    banks = {'A': list(range(size)), 'B': list(range(size, 2*size))}
    stage = list(range(2*span, len(pool)))
    if banking:
        # Lay out each physical bank as one contiguous array of words.
        count = banking['count']
        require(1 <= count <= 16 and span == ((size+count-1)//count)*count, 'wrong slot size')
        rows = span//count
        for base, kind in [(0,'A'),(span,'B')]:
            skew = banking['skew_'+kind.lower()]
            banks[kind] = [base+((x+skew*(x//count))%count)*rows+x//count for x in range(size)]
            require(len(set(banks[kind])) == size, 'aliased bank address')
    taps = {f['cycle']: f['lanes'] for f in run['boundary']}
    origins = run['origins']
    engine = run.get('copy')
    split = run.get('split')
    fragments = suffix_bytes = high = demand = 0
    pending = None
    moved = direct = active = exposed = 0
    releases = borrowed = peak = transfers = 0
    reset_at = run['reset_at'] if channel and run['reset_at']<len(run['trace']) else -1
    cancelled = None
    cuts = run.get('return_path',{}).get('resets', [reset_at] if reset_at>=0 else [])
    history = []
    groups = groupby(run['trace'],key=lambda x:(x['tile'],x['phase'] in ('commit','reset')))
    for (tile,control), group in groups:
        events = list(group)
        if control:
            for e in events:
                require(tile==-1 and e['fill']==0 and not
                        ({'response','grants','fragment','copy'} & e.keys()),'activity on control edge')
                if e['phase']=='reset':
                    require(e['cycle'] in cuts and not e['valid'] and not e['ready'] and
                            e['panel']=='-' and not e['data'],'bad reset')
                    pool = [None]*len(pool)
                    pending = None
                    history.append(cancelled or dict(issued=-1,prefix=0,suffix=0))
                    cancelled = None
            continue
        interrupted = events[-1]['cycle']+1 in cuts
        i, j = origins[tile]
        h, w = min(d, run['m']-i), min(d, run['n']-j)
        current = depth*(h+w)
        victim = None
        if tile+1 < len(origins):
            ni, nj = origins[tile+1]
            require((ni == i) != (nj == j), 'not one retained panel')
            victim = 'B' if ni == i else 'A'
            lanes = slice(d, 2*d) if victim == 'B' else slice(0, d)
            # A truncated epoch can have taps without ever reaching last use.
            width = h if victim=='A' else w
            last = next((e['cycle'] for e in events if e['phase']=='mac'
                         and taps[e['cycle']][lanes][width-1][0]==depth-1),len(run['trace']))
        fill = copied = staged = 0
        released = False
        gathered = {}
        dual = run.get('return_path',{}).get('credits')==2
        reserved = {}
        flight = None
        for e in events:
            t = e['cycle']
            # With no MAC window left, a pending read still belongs
            # to the old stage through drain. Remap it at store entry.
            can_release = e['phase']=='store' or ('recycle' in run and e['phase'] in ('mac','stall'))
            if victim and not released and t > last and can_release:
                bank = banks[victim]
                if engine:
                    # Fixed addresses. Invalidate all previous contents.
                    for addr in bank:
                        pool[addr] = None
                else:
                    bank[:fill], stage[:fill] = stage[:fill], bank[:fill]
                    require(sorted(banks['A'] + banks['B'] + stage) == list(range(len(pool))),
                            'aliased byte allocation')
                released = True
                current -= (w if victim == 'B' else h)*depth
                releases += int(e['phase'] in ('stall', 'mac'))
            if banking:
                ports = set()

                def access(addr):
                    index = addr//rows
                    require(index not in ports,'bank used twice')
                    ports.add(index)

                # Rebuild the return register from physical reads. A blocked
                # response must repeat byte-for-byte without a new request.
                if dual:
                    if 'collect' in e:
                        require(e['collect'] in reserved, 'unknown credit')
                        for lane,value in reserved.pop(e['collect']):
                            require(lane not in gathered,'duplicate collected lane')
                            gathered[lane] = [e['step']-lane%d,value]
                elif flight is not None and 'return_path' in run and 'response' not in e:
                    # The ownership audit checked latency and port selection.
                    require(e['phase']=='stall' and e['step']==flight[1],'advance before return')
                elif flight is not None:
                    issued,step,values = flight
                    mask = channel['mask']
                    ready = mask[t%len(mask)]=='1'
                    require(e['step']==step and e.get('response')==
                            dict(issued=issued,ready=ready,lanes=values),'changed response')
                    if ready:
                        for lane,value in values:
                            require(lane not in gathered,'repeated response lane')
                            gathered[lane] = [step-lane%d,value]
                        flight = None
                    else:
                        require(e['phase']=='stall','advance under backpressure')
                else:
                    require('response' not in e,'unsolicited response')
                incoming = []
                for lane, selected, pos, value in e.get('grants',[]):
                    require(e['phase'] in ('stall','mac') and 0 <= lane < 2*d and
                            0 <= pos < size and -128 <= value < 128, 'invalid bank access')
                    kind = 'A' if lane < d else 'B'
                    addr = banks[kind][pos]
                    access(addr)
                    require((addr//rows)%count == selected and (channel or lane not in gathered),
                            'incorrect bank or duplicate lane')
                    require(pool[addr] == (kind,i if lane<d else j,pos,value%256),'wrong bank value')
                    if channel:
                        incoming.append([lane,value])
                    else:
                        gathered[lane] = [e['step']-lane%d,value]
                if incoming and dual:
                    reserved[t] = incoming
                elif incoming:
                    require(flight is None and (channel['mode']=='elastic' or 'response' not in e),
                            'response overwrite')
                    flight = (t,e['step']+int(e['phase']=='mac'),incoming)
                if e['phase'] in ('mac','stall'):
                    expected = [gathered.get(x,[-1,0]) for x in range(2*d)]
                    if e['phase']=='mac':
                        require(taps[t] == expected,'incomplete or wrong boundary')
                        gathered.clear()
                    else:
                        require(taps[t] == [[-1,0]]*(2*d),'injection while stalled')
            if pending is not None:
                kind, target, start, raw, early = pending
                require(e.get('fragment')==dict(panel=kind,target=target,offset=start,data=raw.hex()),
                        'missing or corrupt fragment')
                require(e['panel'] in ('-','C') and 'copy' not in e, 'fragment writer conflict')
                require(e['phase'] in (('mac','stall','store') if early else ('fragment',)),
                        'wrong fragment phase')
                origin = origins[target][int(kind=='B')]
                for pos,val in enumerate(raw,start):
                    addr = banks[kind][pos]
                    access(addr)
                    pool[addr] = (kind,origin,pos,val)
                pending = None
            else:
                require('fragment' not in e and e['phase']!='fragment','unexpected fragment')
            if e['panel'] in banks:
                kind, off, data = e['panel'], e['offset'], bytes.fromhex(e['data'])
                if split and split['aligned']:
                    require(off//count == (off+len(data)-1)//count, 'crossing aligned offer')
                dest = banks[kind]
                if e['early']:
                    require(kind == victim and off == fill, 'wrong early read')
                    if not released:
                        dest = stage
                require(off+len(data) <= len(dest), 'offer exceeds storage')
                if e['ready']:
                    origin = origins[e['target']][0 if kind == 'A' else 1]
                    head = data
                    if split and dest is not stage:
                        # Bank-major layout: a change in row marks a new word.
                        row = dest[off]%rows
                        cut = next((q for q in range(len(data)) if dest[off+q]%rows!=row),len(data))
                        head = data[:cut]
                        if cut<len(data):
                            raw = data[cut:]
                            pending = (kind,e['target'],off+cut,raw,e['early'])
                            fragments += 1
                            suffix_bytes += len(raw)
                            high = max(high,len(raw))
                            demand += int(not e['early'])
                    for pos, val in enumerate(head, off):
                        if banking and dest is not stage:
                            access(dest[pos])
                        pool[dest[pos]] = (kind, origin, pos, val)
                    transfers += len(data)
                    if e['early']:
                        fill += len(data)
                        if released:
                            direct += len(data)
                        else:
                            staged += len(data)
            if 'copy' in e:
                require(engine and released and e['panel'] in ('C','-'), 'slot conflict')
                chunk = e['copy']
                raw = bytes.fromhex(chunk['data'])
                limit = min(engine['width'],staged-copied)
                if split:
                    limit = min(limit,count-copied%count)
                require(chunk['offset']==copied and len(raw)==limit
                        and raw, 'wrong copy interval')
                for pos, val in enumerate(raw, copied):
                    item = pool[stage[pos]]
                    require(item and item[-1] == val, 'wrong copy data')
                    if banking:
                        access(bank[pos])
                    pool[bank[pos]], pool[stage[pos]] = item, None
                copied += len(raw)
                moved += len(raw)
                active += 1
                exposed += int(e['phase']=='copy')
            require(fill == e['fill'], 'wrong prefetched length')
            if e['phase'] in ('mac','stall'):
                for lane, (q, val) in enumerate(taps[t]):
                    if q < 0:
                        continue
                    kind, org, pos = ('A', i, lane*depth+q) if lane < d else ('B', j, q*w+lane-d)
                    require(pool[banks[kind][pos]] == (kind, org, pos, val % 256),
                            f'wrong input at cycle {t}, lane {lane}')
            peak = max(peak, current+fill)
            borrowed = max(borrowed, fill-space)
        if interrupted:
            cancelled = dict(issued=next(iter(reserved),-1) if dual else (flight[0] if flight else -1),prefix=staged-copied,
                             suffix=len(pending[3]) if pending else 0)
            # A demand fragment counts as a load clock only if it executes.
            if pending and not pending[4]:
                demand -= 1
            continue
        require(flight is None and not reserved and not gathered,'unconsumed bank data')
        require(pending is None,'unfinished fragment')
        if engine:
            require(copied == staged, 'incomplete prefix')
    if channel:
        if 'tags' in run.get('return_path',{}):
            require(run['cancellations']==history,'wrong cancellation history')
        else:
            require(run.get('cancelled')==(history[0] if history else None),'wrong cancelled state')
        require([e['cycle'] for e in run['trace'] if e['phase']=='reset']==cuts,'missing reset')
    if split:
        width = run['bandwidth']
        # All beat start residues reachable from an aligned panel base.
        capacity = max(max(0,x%count+width-count) for x in range(0,width*count,width))
        if split['aligned']:
            capacity = 0
        require(high<=capacity and split==dict(aligned=split['aligned'],capacity=capacity,peak=high,beats=fragments,
                                              bytes=suffix_bytes,loads=demand),'wrong fragment totals')
    if engine:
        require((moved,direct,active,exposed) == tuple(engine[k] for k in ('bytes','direct','clocks','exposed')),
                'copy totals disagree')
    if 'recycle' in run:
        require(run['recycle'] == dict(input_budget=2*size+space, releases=releases,
                                   live_peak=peak, borrowed_peak=borrowed), 'wrong allocation summary')
    require(transfers == run['stats']['read_bytes'], 'read total mismatch')
