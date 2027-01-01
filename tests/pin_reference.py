"""Reconstruct two independent calendars and the physical byte destinations."""
from struct import pack

from test_stream import oracle, sample
from test_model import resident
from test_stream_pins import check_pins


def calendar(job, start, service=None):
    cfg = {k:job[k] for k in ('a','b','size','cache','order','space','width','holds')}
    if start:
        cfg['a'],cfg['b'] = job['replacement']
    # READY runs in absolute time even across cancellation.
    for key in ('read','write'):
        bits = job[key]
        pos = start % len(bits)
        cfg[key] = bits[pos:]+bits[:pos]
    look = job.get('pack_ahead')
    timing = job.get('bank_timing')
    layout = job.get('pack_banks')
    side = cfg['size']
    # Enumerate slots by walking the physical rows. Holes still take
    # addresses. Only the list of logical words skips inactive columns.
    slots = []
    counts = [0,0]
    for z in range(side**2):
        row,col = divmod(z,side)
        bank = (col%2 if row%2==0 else 1-col%2) if layout=='xor' else z%2
        slots.append([bank,counts[bank],z])
        counts[bank] += 1
    ports = job.get('ports')
    c, origins, events, _ = oracle(**cfg,reset=-1,dual=True,priority=job['bus'] in ('priority','fair'),
                                    fair=job['bus']=='fair',
                                    veto_store=(lambda t: service.reserve(start+t)) if service else None,
                                    ports=ports,pack_banks=layout,bank_timing=timing,pack_ahead=look)
    # Label the full calendar before truncation so that a cancelled
    # collection is still checked even if no output was ever offered.
    previous = set()
    previous_offer = None
    for n,row in enumerate(events):
        row['cycle'] += start
        if ports and row['panel']=='C' and (not n or events[n-1]['panel']!='C' or events[n-1]['ready']):
            off = row['offset']
            words = {x//4 for x in range(off,off+len(row['data'])//2)}
            carry = words & previous if ports=='reuse' and off else set()
            previous = words
            fresh = sorted(words-carry)
            pitch = min(side,len(c[0])-origins[row['tile']][1])
            def slot(w):
                cell = (w//pitch)*side+w%pitch
                if layout=='stripe':
                    return [w%2,cell//2,cell]
                return slots[cell]
            rounds = [[]]
            for word in fresh:
                group = rounds[-1]
                if len(group)==2 or (layout and group and slot(group[0])[0]==slot(word)[0]):
                    rounds.append([])
                rounds[-1].append(word)
            # Work backward from the first visible offer. A registered
            # request must precede its return even if reset cuts the trace.
            spacing = 2 if timing=='serial' else 1
            last = n-int(bool(timing and fresh))
            if look:
                row['new_offer'] = True
                if off:
                    # Locate the first legal issue after the preceding offer.
                    # Completion can precede the next visible offer.
                    first = previous_offer+1
                    if look=='guarded' and job['bus'] in ('priority','fair'):
                        # Reconstruct the launch from independent input and
                        # output handshakes. This also covers zero fresh words.
                        while first < n:
                            prev = events[first-1]
                            inp = prev.get('input')
                            if prev['ready'] or not inp or inp['ready']:
                                break
                            first += 1
                    last = first+len(rounds)-1
                previous_offer = n
            i,j = origins[row['tile']]
            buffered = len(carry)
            for k,pair in enumerate(rounds):
                at = last-(len(rounds)-1-k)*spacing
                events[at]['collection'] = [off,buffered,*(pair+[-1,-1])[:2]]
                if layout:
                    events[at]['reads'] = [[w,*slot(w)] for w in pair]
                buffered += len(pair)
                if timing and pair:
                    target = events[at+1]
                    target['collection'] = [off,buffered,-1,-1]
                    target['returns'] = [[w,*slot(w),c[i+w//pitch][j+w%pitch] % (1<<32)]
                                         for w in pair]
    if look:
        # Account for words by conservation, independently of the C++
        # window. Keep accepted bytes separate from already packed bytes.
        active = None
        for row in events:
            if row['phase'] not in ('gather','store'):
                continue
            if row['tile']!=active:
                active = row['tile']
                cursor = live = 0
                done = False
            live += len(row.get('returns',[]))
            pending = len(row.get('reads',[]))
            if 'collection' in row:
                done = pending==0
            if row.pop('new_offer',False):
                end = row['offset']+len(row['data'])//2
                if cursor!=row['offset'] or not done or live!=(end+3)//4-cursor//4:
                    raise AssertionError('reference window incomplete')
                live -= (end//4 if ports=='reuse' else (end+3)//4)-cursor//4
                cursor = end
                done = False
            held = len(row['data'])//2 if row['panel']=='C' and not row['ready'] else 0
            row['state'] = [held,cursor,live,pending,int(done)]
    mask = job['commit']
    # The earliest eligible clock is fixed by the end of the data
    # schedule. This reference has no receiver state machine.
    earliest = start + len(events) + int(job.get('commit_mode') == 'observed')
    while True:
        t = start+len(events)
        fire = t >= earliest and mask[t%len(mask)]=='1'
        events.append(dict(sample(t,'commit'),panel='K',valid=True,ready=fire))
        if fire:
            return cfg,c,origins,events


def cache_usage(segment):
    # Reconstruct complete LRU contents, then subtract the demand bytes
    # still missing at each edge. Run before trimming a cancelled job.
    cfg,_,origins,rows = segment
    m,k,n = len(cfg['a']),len(cfg['b']),len(cfg['b'][0])
    history, sizes, complete = [], {}, []
    for i,j in origins:
        history.extend([('A',i),('B',j)])
        sizes['A',i] = k*min(cfg['size'],m-i)
        sizes['B',j] = k*min(cfg['size'],n-j)
        complete.append(sum(sizes[t] for t in resident(history,cfg['cache'])))
    missing = [0]*len(origins)
    result = {}
    for e in reversed(rows):
        tile = e['tile']
        if tile < 0:
            result[e['cycle']] = complete[-1]
            continue
        result[e['cycle']] = complete[tile]-missing[tile]
        if e['phase']=='load' and e['ready']:
            missing[tile] += len(e['data'])//2
    return result


class OutputCalendar:
    """Assign ordinal numbers to reader opportunities, then subtract stores.

    Each successful contending store removes one opportunity. Under fair
    service the ordinal immediately following a removal is protected.
    """
    def __init__(self,job,first):
        self.first = max(job['reader_start'],first[3][-1]['cycle'])
        mask = job.get('reader_ready','1')
        self.period = len(mask)
        self.slots = [k for k in range(self.period) if mask[(self.first+k)%self.period]=='1']
        self.rank = {k:i for i,k in enumerate(self.slots)}
        self.width = job.get('reader_width',1)
        self.fair = job['output_port']=='fair'
        self.lost = set()
        self.conflicts = []
        self.bind(first[1])

    def bind(self,matrix):
        self.beats = (len(matrix)*len(matrix[0])-1)//self.width+1

    def reserve(self,t):
        periods,pos = divmod(t-self.first,self.period)
        if periods<0 or pos not in self.rank:
            return False
        index = periods*len(self.slots)+self.rank[pos]
        if index-len(self.lost)>=self.beats:
            return False
        veto = self.fair and index-1 in self.lost
        if not veto:
            self.lost.add(index)
        self.conflicts.append([t,int(not veto)])
        return veto

    def release(self):
        periods,pos = divmod(self.beats+len(self.lost)-1,len(self.slots))
        return self.first+periods*self.period+self.slots[pos]


def allocation(job, segments, service=None):
    """Determine the earliest reusable clock from periodic service slots."""
    pub0, pub1 = (seg[3][-1]['cycle'] for seg in segments)
    first = max(job['reader_start'],pub0)
    mask = job.get('reader_ready','1')
    slots = [i for i in range(len(mask)) if mask[(first+i)%len(mask)]=='1']
    width = job.get('reader_width',1)

    def release(matrix):
        last_index = (len(matrix)*len(matrix[0])-1)//width
        periods, pos = divmod(last_index,len(slots))
        return first + periods*len(mask) + slots[pos]

    start = pub1+1
    if service:
        # If a publication coincides with the request, no earlier store
        # could have contended with it. Bind to the newly visible shape.
        if first>=pub1:
            service.bind(segments[1][1])
        elif job['producer_banks']==2:
            start = max(start,service.release()+1)
        third = calendar(job,start,service)
        pub2 = third[3][-1]['cycle']
        owner = int(first>=pub1)+int(first>=pub2)
        matrix = (segments+[third])[owner][1]
        if owner==2:
            service.bind(matrix)
        return third, range(pub1+1,start), owner, service.release(), 4*len(matrix)*len(matrix[0])
    if first<pub1 and job['producer_banks']==2:
        start = max(start,release(segments[0][1])+1)
    third = calendar(job,start)
    pub2 = third[3][-1]['cycle']
    owner = int(first>=pub1)+int(first>=pub2)
    matrix = (segments+[third])[owner][1]
    return third, range(pub1+1,start), owner, release(matrix), 4*len(matrix)*len(matrix[0])


def check(job, got, *, sources=True, offers=True, routes=True):
    if job['bus']=='fair' and (got.get('fair_bus') is not True or 'write_priority' in got):
        raise AssertionError('fair bus schema')
    banks = job.get('producer_banks')
    cut = job['reset']
    first = calendar(job,0)
    segments = [first]
    service = OutputCalendar(job,first) if job.get('output_port') else None
    retained = job.get('update') is not None
    start = 0
    cache = {}
    if retained:
        start = len(first[3])
        if cut < start and not banks:
            raise ValueError('reset precedes the first publication')
        segments.append(calendar(dict(job,replacement=job['update']),start,service))
        cache.update(cache_usage(first))
        cache.update(cache_usage(segments[-1]))
    if banks:
        third, waits, owner, release, owner_bytes = allocation(job,segments,service)
        if service:
            reader = got['reader']
            if (reader.get('port')!=job['output_port'] or reader.get('mask')!=job.get('reader_ready','1')
                    or reader.get('conflicts')!=service.conflicts):
                raise AssertionError('output arbitration')
        cache.update(cache_usage(third))
        third[3][:0] = [sample(t,'bank_wait') for t in waits]
        segments.append(third)
    elif start <= cut < start+len(segments[-1][3]):
        segments[-1][3][cut-start:] = [sample(cut,'reset')]
        segments.append(calendar(job,cut+1))
        if retained:
            cache.update(cache_usage(segments[-1]))
    if retained:
        jobs = [(job['a'],job['b']),job['update'],job['replacement']]
        slot = max(len(b)*min(job['size'],max(len(a),len(b[0]))) for a,b in jobs)
        bank_a,update_bytes,retry_bytes = (4*len(a)*len(b[0]) for a,b in jobs)
        storage = dict(bank_a=bank_a,bank_b=max(update_bytes,retry_bytes))
        if banks:
            storage.update(bank_b=update_bytes,bank_c=retry_bytes if banks==3 else 0)
            if banks==2:
                storage['bank_a'] = max(bank_a,retry_bytes)
        capacity = sum(storage.values())+job['cache']*slot+job['space']
        peak = visible_bytes = 0
        snapshots = [[0,-1,[]]]
    elif 'snapshots' in got:
        raise AssertionError('unexpected consumer trace')
    cells = None
    visible = -1

    stores = []
    tags = []
    limited = job.get('ports') is not None
    if limited!=('collections' in got):
        raise AssertionError('collection schema')
    if (job.get('pack_banks') is not None)!=('bank_reads' in got):
        raise AssertionError('bank schema')
    if (job.get('bank_timing') is not None)!=('bank_returns' in got):
        raise AssertionError('return schema')
    if bool(job.get('pack_ahead'))!=('pack_state' in got):
        raise AssertionError('pack state schema')
    states = iter(got.get('pack_state',[]))
    returned = iter(got.get('bank_returns',[]))
    reads = iter(got.get('bank_reads',[]))
    collections = iter(got.get('collections',[]))
    packed = iter(got.get('routes') or [])
    samples = iter(got.get('offers') or [])
    missing = object()
    discarded = 0
    time = 0
    for gen,(cfg,c,origins,rows) in enumerate(segments):
        pins = got['pins'][time:time+len(rows)]
        if any(f[0]!=gen for f in pins):
            raise AssertionError('pin generation')
        pending = 0
        held = None
        advances = {}
        cols = len(c[0])
        size = 4*len(c)*cols
        for index,e in enumerate(rows):
            if 'state' in e:
                want = [time,gen,e['tile'],*e.pop('state')]
                actual = next(states,None)
                if actual!=want:
                    raise AssertionError(f'clock {time} pack state expected {want} got {actual}')
            for response in e.pop('returns',[]):
                want = [time,time-1,gen,e['tile'],*response]
                actual = next(returned,None)
                if actual!=want:
                    raise AssertionError(f'clock {time} bank return expected {want} got {actual}')
            for read in e.pop('reads',[]):
                actual = next(reads,None)
                if actual!=[time,*read]:
                    raise AssertionError(f'clock {time} bank read expected {read} got {actual}')
            if 'collection' in e:
                want = [time,gen,e['tile'],*e.pop('collection')]
                actual = next(collections,None)
                if actual!=want:
                    raise AssertionError(f'clock {time} collection expected {want} got {actual}')
            if e['phase']=='mac':
                advances[e['tile'],e['step']] = time
            if e['panel']=='C':
                # Track the independent calendar across every blocked edge.
                # Consecutive fires start separate offers even with no idle gap.
                if held is None:
                    held = [gen,time,e['tile'],e['offset']]
                    if routes:
                        # Build the physical order from live cells. A tail
                        # tile skips unused columns in the physical grid.
                        d = cfg['size']
                        i,j = origins[e['tile']]
                        pitch = min(d,cols-j)
                        for x in range(e['offset'],e['offset']+len(e['data'])//2):
                            word,lane = divmod(x,4)
                            r,col = divmod(word,pitch)
                            finish = advances[e['tile'],len(cfg['b'])-1+r+col]
                            want = [time,x,gen,e['tile'],r*d+col,finish,lane]
                            actual = next(packed,None)
                            if actual!=want:
                                raise AssertionError(f'clock {time} byte {x} route expected {want} got {actual}')
                want = [time,*held]
                actual = next(samples,None)
                if offers and want!=actual:
                    raise AssertionError(f'clock {time} offer expected {want} got {actual}')
                if e['ready']:
                    held = None
            if e['phase']=='reset':
                discarded,pending = pending,0
            elif e['panel']=='C' and e['ready']:
                i,j = origins[e['tile']]
                width = min(cfg['size'],cols-j)
                for offset in range(e['offset'],e['offset']+len(e['data'])//2):
                    word,lane = divmod(offset,4)
                    r,s = divmod(word,width)
                    address = 4*((i+r)*cols+j+s)+lane
                    stores.append([time,address,pack('<i',c[i+r][j+s])[lane]])
                    tags.append([gen,time,e['tile'],offset])
                    pending += 1
            elif e['panel']=='K' and e['ready']:
                if pending!=size:
                    raise AssertionError('incomplete commit')
                visible,pending = gen,0
            expected = dict(e,generation=gen,pending=pending,visible=visible)
            if retained:
                if e['panel']=='K' and e['ready']:
                    snapshots.append([time,gen,c])
                    visible_bytes = size
                idle = e['phase'] in ('reset','bank_wait') or visible==gen
                demand = 0 if idle else cache[time]
                reserved = 0 if idle else size
                live = demand+e['fill']+visible_bytes+pending
                if banks:
                    displaced = owner_bytes if visible>owner and time<release else 0
                    live += displaced
                    expected['held_bytes'] = displaced
                peak = max(peak,live)
                expected.update(cache_bytes=demand,visible_bytes=visible_bytes,
                                reserved_bytes=reserved,live=live)
            if job.get('commit_mode') is not None:
                mask = job['commit']
                expected.update(commit_slot=mask[time % len(mask)] == '1',
                                commit_armed=job['commit_mode']=='observed' and index>0
                                and rows[index-1]['panel']=='K'
                                and not rows[index-1]['ready'],
                                commit_fire=e['panel']=='K' and e['ready'])
            if time>=len(got['trace']) or got['trace'][time]!=expected:
                raise AssertionError(f'clock {time} expected {expected} got {got["trace"][time:time+1]}')
            time += 1
        local = [[0]+f[1:] for f in pins]
        cells = check_pins(cfg,job.get('mode','carry'),local,origins,rows,cells)
    if retained:
        if got['initial']!=first[1]:
            raise AssertionError('initial matrix')
        if got['snapshots']!=snapshots:
            for a,b in zip(got['snapshots'],snapshots):
                if a!=b:
                    raise AssertionError(f'clock {min(a[0],b[0])} consumer snapshot mismatch')
            raise AssertionError('consumer snapshot count')
        if peak>capacity or got['footprint']!=dict(storage,slot=slot,capacity=capacity,peak_live=peak):
            raise AssertionError('retained footprint')
    if next(states,missing) is not missing:
        raise AssertionError('extra pack state')
    if next(returned,missing) is not missing:
        raise AssertionError('extra bank return')
    if next(reads,missing) is not missing:
        raise AssertionError('extra bank read')
    if next(collections,missing) is not missing:
        raise AssertionError('extra collection')
    if routes and next(packed,missing) is not missing:
        raise AssertionError('extra packed byte')
    if offers and next(samples,missing) is not missing:
        raise AssertionError('extra offer')
    if time!=len(got['trace']) or time!=len(got['pins']):
        raise AssertionError('extra clock')
    if got['sink']!=dict(discarded=discarded,boundary=time,visible=gen,bytes=size,pending=0):
        raise AssertionError('sink state')
    tx = dict(generation=gen,commit_ready=job['commit'],commit_cycle=time-1,
              discarded_bytes=discarded,committed_bytes=size)
    if got['transaction']!=tx or got['stats']['write_bytes']!=len(stores) or got['origins']!=origins:
        raise AssertionError('transaction')
    if sources:
        if len(got.get('store_sources',[]))!=len(tags):
            raise AssertionError('source count')
        for (t,addr,_),want,actual in zip(stores,tags,got['store_sources']):
            if want!=actual:
                raise AssertionError(f'clock {t} address {addr} source expected {want} got {actual}')
    for want,actual in zip(stores,got['stores']):
        if want!=actual:
            raise AssertionError(f'clock {want[0]} address {want[1]} expected {want[2]} got {actual}')
    if len(stores)!=len(got['stores']):
        raise AssertionError('store count')
    if c!=got['c']:
        raise AssertionError('snapshot')
