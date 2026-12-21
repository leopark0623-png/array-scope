"""Compare stream captures with independent cache timestamps and PE prefix sums."""
from .banking import rounds
from .edges import expected, FIELDS, require


def slots(run, generation):
    return run['splits'][generation][0] if 'splits' in run else run['cache']


def handoff(run, event):
    return ('footprint' in run and event['generation']==0 and
            event['phase']=='commit' and event['ready'])


def check(run, jobs, path=None):
    """jobs contains (A,B) pairs, including initial, update and retry for retention."""
    d = run['size']
    retained = 'footprint' in run
    if retained:
        require(len(jobs)==3,'need initial, update and retry jobs')
    banking = run.get('banking')
    reads = waits = longest = 0
    frames = iter(run['inspection'])
    mismatches = []
    active = None
    generation = 0
    stamps = {}
    samples = 0
    peak = 0
    reused = 0
    prior = -1
    for clock,event in enumerate(run['trace']):
        require(event['cycle']==clock,'nonconsecutive trace')
        require((not retained or 'generation' in event) and event.get('generation',generation)==generation,'wrong transaction')
        if 'grants' in event:
            require(banking and event['phase'] in ('mac','stall') and event['grants'],
                    'unexpected bank grants')
        if handoff(run,event) or event['phase']=='reset':
            if event['phase']=='reset':
                require(generation==int(retained),'unexpected reset generation')
            else:
                require(active is not None and prior==rows*cols-1 and not controls,
                        'incomplete retained result')
            generation += 1
            stamps.clear()
            active = None
            prior = -1
            continue
        if event['phase'] not in ('mac','stall'):
            continue
        frame = next(frames,None)
        tile = event['tile']
        require(frame is not None and frame['cycle']==clock and
                frame['generation']==generation and frame['tile']==tile,'missing or misaligned sample')
        if active!=tile:
            require(tile==prior+1 and (active is None or not controls),'unexpected tile change')
            active = prior = tile
            a,b = jobs[min(generation,len(jobs)-1)]
            m,k,n = len(a),len(b),len(b[0])
            rows,cols = (m+d-1)//d,(n+d-1)//d
            if path is not None:
                require(sorted(path)==list(range(rows*cols)),'invalid path')
                r,c = divmod(path[tile],cols)
            elif run['order']=='col':
                c,r = divmod(tile,rows)
            else:
                require(run['order'] in ('row','snake'),'explicit path required')
                r,c = divmod(tile,cols)
                if run['order']=='snake' and r%2:
                    c = cols-1-c
            i,j = r*d,c*d
            left,top = a[i:i+d],[row[j:j+d] for row in b]
            tags = [('A',r),('B',c)]
            sizes = [len(left)*k,len(top[0])*k]
            hits = [tag in stamps for tag in tags]
            for q,tag in enumerate(tags):
                if hits[q]:
                    reused += sizes[q]
                stamps[tag] = (2*tile+q,sizes[q])
            while len(stamps)>slots(run,generation):
                del stamps[min(stamps,key=stamps.get)]
            resident = sum(pair[1] for pair in stamps.values())
            peak = max(peak,resident)
            controls = []
            packets = []
            if banking:
                plan = rounds(left,top,d,banking['count'],banking['skew_a'],banking['skew_b'])
            for step in range(k+len(left)+len(top[0])-2):
                if run['stalls'] and step%5==2:
                    controls.append(('stall',step))
                    packets.append([])
                groups = next(plan) if banking else [[]]
                reads += sum(map(len, groups))
                waits += len(groups)-1
                longest = max(longest,len(groups))
                packets.extend(groups)
                controls.extend([('stall',step)]*(len(groups)-1))
                controls.append(('mac',step))
            epoch = dict(a=left,b=top,enable=''.join('1' if p=='mac' else '0' for p,_ in controls))
            refs = expected(dict(size=d,epochs=[epoch]))
            next(refs)  # Implicit tile clear takes no port clock.
        require(controls and controls.pop(0)==(event['phase'],event['step']),'bad mesh control')
        if banking:
            require(event.get('grants',[]) == packets.pop(0), 'incorrect bank grant')
        if 'recycle' in run and tile+1 < rows*cols:
            # A snake changes rows only at a turn. Invalidate once the
            # retiring operand has no remaining skewed input lanes.
            victim = 0 if (tile+1) % cols == 0 else 1
            if tags[victim] in stamps and event['step'] >= k + sizes[victim]//k - 1:
                del stamps[tags[victim]]
                resident -= sizes[victim]
        require(frame['origin']==[i,j] and frame['resident']==resident and
                frame['hits']==hits,'cache metadata mismatch')
        cells = frame['cells']
        require(len(cells)==d*d,'missing cells')
        for pos,(want,got) in enumerate(zip(next(refs)[3],cells)):
            samples += 1
            require(len(got)==5 and all(type(x) is int for x in got),'invalid PE sample')
            if want!=got:
                mismatches.append(dict(cycle=clock,tile=tile,row=pos//d,col=pos%d,
                                       fields=[f for f,x,y in zip(FIELDS,want,got) if x!=y],
                                       expected=want,observed=got))
    require(generation==run['stats']['resets']+int(retained),'missing generation')
    require(next(frames,None) is None and len(run['trace'])==run['stats']['cycles'],
            'extra frame or incomplete trace')
    require(active is not None and prior==rows*cols-1 and not controls,'incomplete computation')
    if banking:
        count = banking['count']
        require([reads, waits, longest, 2*d, ((d*k+count-1)//count)*count] ==
                [banking[key] for key in ('reads','waits','rounds_max','lane_bytes','slot_bytes')],
                'bank totals disagree')
    return dict(samples=samples,peak=peak,reused=reused,mismatches=mismatches)
