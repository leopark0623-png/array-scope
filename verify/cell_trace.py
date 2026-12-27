"""Join final-job PE updates to wall clocks, independently of diagnostic delivery."""
from verify.diagnose import require
from verify.sink_probes import sample


def arithmetic(job, gold, a, b, depth):
    """Audit a serial, resident split-K result using signed input prefixes."""
    m, k, n = len(a), len(b), len(b[0])
    count = m*n
    events = job['events']
    wall = [t for t,row in enumerate(job['coupled']) if row[19]]
    require([job['coupled'][t][18] for t in wall]==list(range(len(events))),
            'local-to-wall map is incomplete')
    require(len(events)==len(gold['events']) and wall and
            job['publication_clocks']==wall[-1]+1 and
            job['commit']==gold['commit'] and job['commit'][1]==len(events)-1,
            'publication timing mismatch')
    require(len(job['c'])==count and all(type(x) is int for x in job['c']), 'matrix shape')
    start = max(t for t,e in enumerate(gold['events']) if e[0]=='I')
    rows = [[] for _ in range(count)]
    samples = {}
    for u in job['updates']:
        require(type(u) is list and len(u)==6 and all(type(v) is int for v in u),
                'bad PE sample')
        local,cell,q,x,y,total = u
        require(0<=local<len(events) and events[local][0]=='T' and events[local][4]==1,
                'sample outside accepted mesh tick')
        if local<start:
            continue
        require(0<=cell<count and 0<=q<k and (cell,q) not in samples,'bad PE coordinate')
        samples[cell,q] = (local,x,y,total)
    require(len(samples)==count*k,'missing product')

    ticks = {}
    for local,(e,g) in enumerate(zip(events,gold['events'],strict=True)):
        require(len(e)==len(g) and e[:5]==g[:5], 'changed event schedule')
        if local<start or not e[4]:
            continue
        op,base,pos,size = e[:4]
        if op=='T':
            require((base,pos) not in ticks,'duplicate step')
            ticks[base,pos] = local
        if op in ('M','C'):
            for lane in range(size if op=='M' else size//4):
                got = e[5+lane]
                require(type(got) is int, 'invalid lane')
                rows[pos+lane].append([wall[local],op,base,None,None,g[5+lane],got])
    require(events[-1][0]=='V' and events[-1][4]==1,'no publication')
    for cell,path in enumerate(rows):
        i,j = divmod(cell,n)
        panel = dot = 0
        for q in range(k):
            base = q-q%depth
            if q==base:
                panel = 0
            local,x,y,total = samples[cell,q]
            require(ticks.get((base,i+j+q-base))==local,'wrong wavefront edge')
            require((x,y)==(a[i][q],b[q][j]),'operand mismatch')
            panel += x*y
            dot += x*y
            path.append([wall[local],'T',q,x,y,panel,total])
        require(dot==gold['c'][cell], 'reference dot mismatch')
        path.append([wall[-1],'V',k,None,None,dot,job['c'][cell]])
        path.sort(key=lambda e:e[0])
        require([e[1] for e in path if e[1]!='T']==['M']*((k+depth-1)//depth)+['C','V'],
                'missing merge or staging event')
    return rows


def diagnostic(expected, observed):
    """A prefix may end before a required transfer. Never pad it with idle."""
    require(len(observed)<=len(expected),'trailing capture')
    first = None
    for t,beat in enumerate(observed):
        sample(beat)
        if beat!=expected[t] and first is None:
            first = t
    final = max((t for t,b in enumerate(expected) if b[2] and b[3]),default=None)
    require(final is not None, 'reference missing accepted descriptor')
    return dict(first=first, status='mismatch' if first is not None else
                'complete' if len(observed)>final else 'pending')


def verdict(paths, expected, observed):
    first = min((t for path in paths for t,_,_,_,_,want,got in path
                 if t<len(observed) and want!=got),default=None)
    published = paths[0][-1][0]<len(observed)
    wrong = [i for i,p in enumerate(paths) if published and p[-1][5]!=p[-1][6]]
    return dict(first=first, matrix=('pending' if not published else 'wrong' if wrong else 'correct'),
                wrong=wrong, descriptor=diagnostic(expected,observed))
