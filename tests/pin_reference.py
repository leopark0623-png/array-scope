"""Reconstruct two independent calendars and the physical byte destinations."""
from struct import pack

from test_stream import oracle, sample
from test_stream_pins import check_pins


def calendar(job, start):
    cfg = {k:job[k] for k in ('a','b','size','cache','order','space','width','holds')}
    if start:
        cfg['a'],cfg['b'] = job['replacement']
    # READY runs in absolute time even across cancellation.
    for key in ('read','write'):
        bits = job[key]
        pos = start % len(bits)
        cfg[key] = bits[pos:]+bits[:pos]
    ports = job.get('ports')
    c, origins, events, _ = oracle(**cfg,reset=-1,dual=True,priority=job['bus']=='priority',ports=ports)
    # Label the full calendar before truncation so that a cancelled
    # collection is still checked even if no output was ever offered.
    previous = set()
    for n,row in enumerate(events):
        row['cycle'] += start
        if ports and row['panel']=='C' and (not n or events[n-1]['panel']!='C' or events[n-1]['ready']):
            off = row['offset']
            words = {x//4 for x in range(off,off+len(row['data'])//2)}
            carry = words & previous if ports=='reuse' and off else set()
            previous = words
            fresh = sorted(words-carry)
            rounds = [fresh[k:k+2] for k in range(0,len(fresh),2)] or [[]]
            for k,pair in enumerate(rounds):
                at = n+1-len(rounds)+k
                events[at]['collection'] = [off,len(carry)+2*k,*(pair+[-1,-1])[:2]]
    mask = job['commit']
    while True:
        t = start+len(events)
        fire = mask[t%len(mask)]=='1'
        events.append(dict(sample(t,'commit'),panel='K',valid=True,ready=fire))
        if fire:
            return cfg,c,origins,events


def check(job, got, *, sources=True, offers=True, routes=True):
    cut = job['reset']
    first = calendar(job,0)
    segments = [first]
    if 0 <= cut < len(first[3]):
        first[3][cut:] = [sample(cut,'reset')]
        segments.append(calendar(job,cut+1))

    stores = []
    tags = []
    limited = job.get('ports') is not None
    if limited!=('collections' in got):
        raise AssertionError('collection schema')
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
        check_pins(cfg,job.get('mode','carry'),[[0]+f[1:] for f in pins],origins,rows)
        pending = 0
        held = None
        advances = {}
        cols = len(c[0])
        size = 4*len(c)*cols
        for e in rows:
            visible = -1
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
            if time>=len(got['trace']) or got['trace'][time]!=expected:
                raise AssertionError(f'clock {time} expected {expected} got {got["trace"][time:time+1]}')
            time += 1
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
