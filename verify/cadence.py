"""Unstaged reference calendar built solely from external inputs."""
from struct import pack
from .edges import require
from .flight import unpack

IDLE, HOLD, ADVANCE = range(3)


def calendar(a,b,width,read,write,reset,stalls):
    """Preserve the one-tile six-field event interface."""
    for event in tiled(a,b,width,read,write,reset,stalls,max(len(a),len(b[0])),2,'row'):
        yield event[:-1]


def tiled(a,b,width,read,write,reset,stalls,size,cache,order):
    """Yield action, generation, panel, offset, payload, acceptance and visit ID."""
    m,k,n = len(a),len(b),len(b[0])
    require(all(len(row)==k for row in a) and all(len(row)==n for row in b),
            'bad dimensions')
    require(type(width) is int and width>0 and type(reset) is int and reset>=-1 and
            all('1' in x and set(x)<={'0','1'} for x in (read,write)),'bad policy')
    c = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    require(type(size) is int and size>0 and type(cache) is int and cache>=2,
            'bad tile or cache size')
    origins = [(i,j) for i in range(0,m,size) for j in range(0,n,size)]
    if isinstance(order,list):
        require(all(type(x) is int for x in order) and sorted(order)==list(range(len(origins))),
                'invalid path')
        origins = [origins[x] for x in order]
    elif order=='col':
        origins.sort(key=lambda ij:ij[1])
    elif order=='snake':
        origins.sort(key=lambda ij:(ij[0],-ij[1] if ij[0]//size%2 else ij[1]))
    else:
        require(order=='row','invalid order')

    def attempt(start,g):
        t = start
        recent = []
        for tile,(i,j) in enumerate(origins):
            h,w = min(size,m-i),min(size,n-j)
            tags = [('A',i),('B',j)]
            needs = [name for name,pos in tags if (name,pos) not in recent]
            recent = (tags[::-1]+[tag for tag in recent if tag not in tags])[:cache]
            raw = {'A':bytes(x%256 for row in a[i:i+h] for x in row),
                   'B':bytes(x%256 for row in b for x in row[j:j+w]),
                   'C':b''.join(pack('<i',x) for row in c[i:i+h] for x in row[j:j+w])}
            for panel in needs+['C']:
                if panel=='C':
                    for step in range(k+h+w-2):
                        if stalls and step%5==2:
                            yield HOLD,g,'-',0,'',False,tile
                            t += 1
                        yield ADVANCE,g,'-',0,'',False,tile
                        t += 1
                mask = write if panel=='C' else read
                for pos in range(0,len(raw[panel]),width):
                    data = raw[panel][pos:pos+width].hex()
                    while mask[t%len(mask)]=='0':
                        yield IDLE,g,panel,pos,data,False,tile
                        t += 1
                    yield IDLE,g,panel,pos,data,True,tile
                    t += 1

    for t,event in enumerate(attempt(0,0)):
        if t==reset:
            yield IDLE,0,'-',0,'',False,-1
            yield from attempt(t+1,1)
            return
        yield event


def audit(run,a,b,width,read,write,reset,stalls,guard=None,*,layout=None):
    """Check the full clean trace or localize a timing mutation at its first edge."""
    size,cache,order = layout or (max(len(a),len(b[0])),2,'row')
    plan = list(tiled(a,b,width,read,write,reset,stalls,size,cache,order))
    visits = {}
    trace = run['trace']
    require(run['flight'].get('guard')==guard and type(guard) is type(run['flight'].get('guard')),
            'guard format changed')
    actual = [IDLE]*len(trace)
    previous = -1
    for row in run['flight']['samples']:
        require(type(row) is list and len(row)==5 and all(type(x) is int for x in row),
                'bad sample')
        t,g,tile,enable,word = row
        require(previous<t<len(trace) and tile>=0 and g==int(0<=reset<t)
                and enable in (0,1),'bad sample order or tag')
        unpack(word,guard)
        visits[t] = tile
        previous = t
        actual[t] = ADVANCE if enable else HOLD
    first = None
    for t,e in enumerate(trace):
        require(type(e['cycle']) is int and e['cycle']==t,'bad clock')
        if first is not None:
            continue
        require(t<len(plan),'extra clock')
        action,_,panel,pos,data,fire,tile = plan[t]
        if action!=actual[t]:
            first = dict(cycle=t,field='action',expected=action,actual=actual[t])
            continue
        require(not action or visits[t]==tile,'bad sample tile')
        if layout and e['panel']!=panel:
            first = dict(cycle=t,field='panel',expected=ord(panel),actual=ord(e['panel']))
            continue
        require(e['valid'] is (panel!='-') and e['panel']==panel and e['ready'] is fire
                and type(e['offset']) is int and e['offset']==pos and e['data']==data
                and type(e['target']) is int and e['target']==(-1 if panel=='-' else tile)
                and e['early'] is False,
                'incorrect bus event at '+str(t))
    require(first is not None or len(trace)==len(plan),'truncated trace')
    expected = dict(matched=first['cycle'] if first else len(plan),first=first)
    require(run['advance_watch']==expected,'monitor disagrees with calendar')
    return dict(expected=[e[0] for e in plan],observed=actual,first=first)
