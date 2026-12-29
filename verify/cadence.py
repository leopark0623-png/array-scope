"""Single-tile reference calendar built solely from external inputs."""
from struct import pack
from .edges import require
from .flight import unpack

IDLE, HOLD, ADVANCE = range(3)


def calendar(a,b,width,read,write,reset,stalls):
    """Yield action, generation, panel, byte offset, payload and acceptance."""
    m,k,n = len(a),len(b),len(b[0])
    require(all(len(row)==k for row in a) and all(len(row)==n for row in b),
            'bad dimensions')
    require(type(width) is int and width>0 and type(reset) is int and reset>=-1 and
            all('1' in x and set(x)<={'0','1'} for x in (read,write)),'bad policy')
    c = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    raw = {p:bytes(x%256 for row in matrix for x in row)
           for p,matrix in [('A',a),('B',b)]}
    raw['C'] = b''.join(pack('<i',v) for row in c for v in row)

    def attempt(start,g):
        t = start
        for panel in 'ABC':
            if panel=='C':
                for step in range(k+m+n-2):
                    if stalls and step%5==2:
                        yield HOLD,g,'-',0,'',False
                        t += 1
                    yield ADVANCE,g,'-',0,'',False
                    t += 1
            mask = write if panel=='C' else read
            for pos in range(0,len(raw[panel]),width):
                data = raw[panel][pos:pos+width].hex()
                while mask[t%len(mask)]=='0':
                    yield IDLE,g,panel,pos,data,False
                    t += 1
                yield IDLE,g,panel,pos,data,True
                t += 1

    for t,event in enumerate(attempt(0,0)):
        if t==reset:
            yield IDLE,0,'-',0,'',False
            yield from attempt(t+1,1)
            return
        yield event


def audit(run,a,b,width,read,write,reset,stalls,guard=None):
    """Check the full clean trace or localize a timing mutation at its first edge."""
    plan = list(calendar(a,b,width,read,write,reset,stalls))
    trace = run['trace']
    require(run['flight'].get('guard')==guard and type(guard) is type(run['flight'].get('guard')),
            'guard format changed')
    actual = [IDLE]*len(trace)
    previous = -1
    for row in run['flight']['samples']:
        require(type(row) is list and len(row)==5 and all(type(x) is int for x in row),
                'bad sample')
        t,g,tile,enable,word = row
        require(previous<t<len(trace) and tile==0 and g==int(0<=reset<t)
                and enable in (0,1),'bad sample order or tag')
        unpack(word,guard)
        previous = t
        actual[t] = ADVANCE if enable else HOLD
    first = None
    for t,e in enumerate(trace):
        require(type(e['cycle']) is int and e['cycle']==t,'bad clock')
        if first is not None:
            continue
        require(t<len(plan),'extra clock')
        action,_,panel,pos,data,fire = plan[t]
        if action!=actual[t]:
            first = dict(cycle=t,field='action',expected=action,actual=actual[t])
            continue
        require(e['valid'] is (panel!='-') and e['panel']==panel and e['ready'] is fire
                and type(e['offset']) is int and e['offset']==pos and e['data']==data
                and e['target']==(-1 if panel=='-' else 0) and e['early'] is False,
                'incorrect bus event at '+str(t))
    require(first is not None or len(trace)==len(plan),'truncated trace')
    expected = dict(matched=first['cycle'] if first else len(plan),first=first)
    require(run['advance_watch']==expected,'monitor disagrees with calendar')
    return dict(expected=[e[0] for e in plan],observed=actual,first=first)
