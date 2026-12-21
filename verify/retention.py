"""Check a retained result against independent absolute-time schedules and LRU tags."""
from pathlib import Path
import sys
from .edges import require
from .stores import reference

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from test_replace import calendar
from test_stream import sample
from test_model import layout


def allocation(jobs,d,slots,stage):
    lengths = [4*len(a)*len(b[0]) for a,b in jobs]
    largest = max(len(b)*max(h,w) for a,b in jobs
                  for _,_,h,w in layout(len(a),len(b[0]),d,'row'))
    return dict(bank_a=lengths[0],bank_b=max(lengths[1:]),slot=largest,
                capacity=lengths[0]+max(lengths[1:])+slots*largest+stage)


def annotate(log,job,gen,first_bytes,opts):
    """Derive occupancy from tag timestamps and accepted packets, never DUT counters."""
    d,order,slots = opts[:3]
    a,b = job
    n = len(b[0])
    tiles = list(layout(len(a),n,d,order))
    stamps = {}
    current = None
    staged = 0
    for e in log:
        tile = e['tile']
        done = e['panel']=='K' and e['ready']
        if tile>=0 and current!=tile:
            current = tile
            i,j,h,w = tiles[tile]
            active = {('A',i):h*len(b),('B',j):w*len(b)}
            # Keep both current tags, then the most recently used idle tags.
            missing = sum(v for k,v in active.items() if k not in stamps)
            for ix,(tag,length) in enumerate(active.items()):
                stamps[tag] = (tile*2+ix,length)
            kept = sorted(stamps,key=stamps.get,reverse=True)[:slots]
            stamps = {k:stamps[k] for k in kept}
            full = sum(v for _,v in stamps.values())
            cache = full-missing+staged
        if e['panel'] in ('A','B') and not e['early'] and e['ready']:
            cache += len(e['data'])//2
        if e['phase'] in ('mac','stall','store','drain'):
            require(cache==full,'reference cache incomplete')
        staged = e['fill']
        if done:
            cache = 0
        visible = gen if done else (0 if gen else -1)
        size = 4*len(a)*n
        published = size if done else (first_bytes if gen else 0)
        e.update(visible=visible,visible_bytes=published,reserved_bytes=0 if done else size,
                 cache_bytes=cache,live=cache+staged+published+e['pending'])


def check(run,jobs,opts,reset,splits=None,cost=0,wait=0,controller=None,deny=None,repeat=0,caps=None,prepare=False,dual=False,priority=False):
    require(not priority or dual,'arbitration requires concurrent offers')
    require(run.get('write_priority',False) is priority,'wrong arbitration mode')
    require(run.get('retry_ports',1)==(2 if dual else 1),'wrong retry ports')
    require(not repeat or controller is not None,'repeat without controller')
    require(run.get('denied_read_at')==deny,'wrong denied read clock')
    require(run.get('retry_wait',0)==wait,'wrong retry wait')
    require(len(jobs)==3 and run['reset_at']==reset,'wrong retained sequence')
    d,order,slots,width,stage,holds,read,write,commit = opts
    require((run['size'],run['order'],run['cache'],run['bandwidth'],run['stage'],
             run['stalls'],run['read_ready'],run['write_ready'])==opts[:8],'wrong configuration')
    cap = allocation(jobs,d,slots,stage)
    if splits is None:
        require('splits' not in run and 'switch_cost' not in run,'unexpected split')
        splits = [(slots,stage)]*3
    else:
        require(len(splits)==3 and tuple(splits[0])==(slots,stage) and
                run['splits']==list(map(list,splits)) and run['switch_cost']==cost,
                'wrong split schedule')
        cap['capacity'] = max(allocation(jobs,d,l,s)['capacity'] for l,s in splits)
    if controller is not None:
        bits,modulus,actions,cut = controller
        require(len(actions)==modulus*(1<<bits),'incomplete retry table')
        cap['capacity'] = max([cap['capacity']]+[allocation(jobs,d,l,s)['capacity']
                                               for l,s,_ in actions])
    if prepare:
        require(controller is not None and bits>0 and modulus==2,'invalid pair configuration')
    else:
        require('prepared' not in run,'unexpected prepared pair')
    chosen = None
    if caps is not None:
        require(controller is not None and len(caps) in (1,len(actions)),'bad cap rows')
        a,b = jobs[2]
        count = len(list(layout(len(a),len(b[0]),d,order)))-1
        for row,(_,limit,_) in enumerate(actions):
            v = caps[row%len(caps)]
            require(len(v)==count and all(0<=x<=limit for x in v),'invalid tile limits')
    else:
        require('retry_caps' not in run,'unexpected limits')
    expected = []
    def sample_history():
        require(not repeat or 1<=bits<=repeat<=64,'invalid repeat window')
        require(len(expected)>reset>=repeat+bits,'incomplete repeated history')
        history = 0
        for j in range(bits):
            history = 2*history+int(any(expected[t]['panel'] in ('A','B') and
                                        expected[t]['ready'] for t in (j,j+repeat)))
        return history

    discarded = 0
    routes = []
    for gen,job in enumerate(jobs):
        l,s = splits[gen]
        local = (d,order,l,width,s,holds,read,write,commit)
        delay = cost if gen and splits[gen]!=splits[gen-1] else 0
        setup = delay
        if gen==2:
            delay += wait
        start = len(expected)
        if gen==2 and caps is not None:
            # The entire pre-reset reference prefix is now known.
            word = sample_history()
            chosen = caps[(word*modulus+reset%modulus)%len(caps)]
            require(run.get('retry_caps')==list(chosen),'wrong tile limits')
        result,origins,log = calendar(job,start+delay,gen,*local,deny=deny,caps=chosen,
                                      dual=dual and gen==2,priority=priority and gen==2)
        routes.append(reference(job,d,order)[2])
        annotate(log,job,gen,cap['bank_a'],local)
        size = 4*len(job[0])*len(job[1][0])
        log[:0] = [dict(sample(t,'switch' if t<start+setup else 'wait'),
                        generation=gen,visible=0,
                        visible_bytes=cap['bank_a'],live=cap['bank_a'],reserved_bytes=size,
                        cache_bytes=0,pending=0) for t in range(start,start+delay)]
        if gen==0:
            require(run['initial']==result and reset>=len(log),'invalid initial publication')
            expected.extend(log)
        elif gen==1 and reset<len(expected)+len(log):
            expected.extend(log[:reset-len(expected)])
            discarded = expected[-1]['pending']
            expected.append(dict(sample(reset,'reset'),generation=1,visible=0,
                visible_bytes=cap['bank_a'],live=cap['bank_a'],reserved_bytes=0,
                cache_bytes=0,pending=0))
        else:
            expected.extend(log)
            break
    if controller is not None:
        # Derive the address from the reference prefix. No observed DUT
        # metadata participates in selecting the row or the reset edge.
        boundary = next((e['cycle']+1 for e in expected if e['generation']==1
                         and e['panel']=='C' and e['ready'] and e['pending']==cut),None)
        require(run.get('reset_after')==cut and boundary==reset,'wrong cut event')
        history = sample_history()
        if prepare:
            ready = repeat+bits+1
            require(ready<=boundary,'premature pair selection')
            base = 2*history
            rows = [list(actions[i])+(list(caps[i%len(caps)]) if caps is not None else [])
                    for i in (base,base+1)]
            require(run.get('prepared')==dict(base=base,ready=ready,rows=rows),
                    'wrong prepared pair')
        index = history*modulus+boundary%modulus
        obs = dict(bits=bits,history=history,modulus=modulus,index=index)
        if repeat:
            def word(start):
                return sum(1<<(bits-1-j) for j,e in enumerate(expected[start:start+bits])
                           if e['panel'] in ('A','B') and e['ready'])
            obs.update(first=word(0),second=word(repeat),repeat_after=repeat)
        require(run.get('observation')==obs,'wrong controller observation')
        require(tuple(actions[index])==(*splits[2],wait),'wrong retry action')
    if deny is not None:
        require(0<=deny<len(expected) and read[deny%len(read)]=='1','unavailable read slot')
        frame = expected[deny]
        if 'input' in frame:
            require(not frame['input'].get('contended'),'denied read had no grant')
            frame = dict(frame['input'],valid=True)
        require(frame['panel'] in ('A','B') and frame['valid'] and not frame['ready'],
                'target did not hold an input offer')
    require(len(run['trace'])==run['stats']['cycles']==len(expected),'length mismatch')
    require(run['c']==result and run['origins']==origins,'wrong final matrix or route')
    require(run['stats']['resets']==gen-1,'wrong reset count')
    final_size = len(result)*len(result[0])*4
    require(run['transaction']==dict(generation=gen,commit_ready=commit,
            discarded_bytes=discarded,committed_bytes=final_size,commit_cycle=len(expected)-1),
            'wrong final transaction')
    stores = []
    for got,e in zip(run['trace'],expected):
        require(got==e,f"retention mismatch at clock {e['cycle']}")
        if e['panel']=='C' and e['ready']:
            indices = routes[e['generation']][e['tile']]
            for lane,value in enumerate(bytes.fromhex(e['data'])):
                stores.append([e['cycle'],indices[e['offset']+lane],value])
    require(len(stores)==run['stats']['write_bytes']==cap['bank_a']+discarded+final_size,
            'wrong write count')
    extra = [dict(e['input'],valid=True,early=True) for e in expected if 'input' in e]
    channels = expected+extra
    reads = [e for e in channels if e['panel'] in ('A','B') and e['ready']]
    require(run['stats']['read_bytes']==sum(len(e['data'])//2 for e in reads),
            'wrong read count')
    require(run['stats']['prefetched']==sum(len(e['data'])//2 for e in reads if e['early']),
            'wrong prefetch count')
    require(run['stats']['blocked']==sum(e['valid'] and not e['ready'] for e in channels),
            'wrong blocked count')
    require(run['stats']['drain']==sum(e['phase']=='drain' for e in expected),
            'wrong drain count')
    require(run['stats']['peak_bytes']==max(e['fill'] for e in expected),'wrong peak fill')
    if 'stores' in run:
        require(run['stores']==stores,'store mismatch')
    cap['peak_live'] = max(e['live'] for e in expected)
    require(run['footprint']==cap,'wrong memory totals')
    return cap
