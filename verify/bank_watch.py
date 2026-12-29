"""Rebuild unstaged banked execution from operands and service masks."""
from itertools import groupby
from typing import NamedTuple

from .banking import rounds, calendar
from .cadence import tiled
from .edges import require
from .flight import word
from .return_path import reservation


class Policy(NamedTuple):
    size: int = 4
    banks: int = 4
    width: int = 4
    a: int = 0
    b: int = 0
    mode: str = 'elastic'
    mask: str = '1'
    read: str = '1'
    write: str = '1'
    stalls: bool = False
    reset: int = -1


class Link(NamedTuple):
    policy: str
    latency: tuple[int, ...]


def schedule(job, p, skip=None, *, link=None, reverse_tie=False):
    """Expand an always-ready bus plan, replacing mesh slots by bank queues."""
    a,b = job
    d = p.size
    require(p.mode in ('','serial','elastic') and 1<=d<=16 and
            1<=p.banks<=16 and 0<p.width<=p.banks and p.banks%p.width==0 and
            0<=min(p.a,p.b)<=max(p.a,p.b)<p.banks and p.reset>=-1 and
            (p.mode or (p.reset<0 and p.mask=='1')), 'bad bank policy')
    for mask in (p.mask,p.read,p.write):
        require(isinstance(mask,str) and len(mask)<=64 and '1' in mask and set(mask)<={'0','1'},
                'bad mask')
    bus = list(tiled(a,b,p.width,'1','1',-1,False,d,2,'snake'))
    cols = (len(b[0])+d-1)//d

    def attempt(t,g,cancelled=-1):
        slots = None
        if link is not None:
            require(link.policy in ('drain','tagged') and p.mode in ('serial','elastic')
                    and 1<=len(link.latency)<=64
                    and all(type(x) is int and 1<=x<=64 for x in link.latency),
                    'bad variable-latency link')
            slots = reservation(link._asdict(),p.mask,cancelled,t)
            slots['reverse_tie'] = reverse_tie

        for visit,block in groupby(bus,lambda e:e[-1]):
            row,col = divmod(visit,cols)
            i,j = row*d,(cols-1-col if row%2 else col)*d
            left = a[i:i+d]
            top = [r[j:j+d] for r in b]
            for wave,segment in groupby(block,lambda e:bool(e[0])):
                if not wave:
                    for _,_,panel,off,data,_,_ in segment:
                        mask = p.write if panel=='C' else p.read
                        while True:
                            fire = mask[t%len(mask)]=='1'
                            yield (panel,off,data,fire,visit),[],None,None
                            t += 1
                            if fire:
                                break
                    continue
                plan = rounds(left,top,d,p.banks,p.a,p.b)
                # Dot-product prefixes at each physical PE, including padded zeros.
                sums = [0]*(d*d)
                signature = 0
                for phase,step,grants,response in calendar(plan,t,p.stalls,p.mode,p.mask,slots,skip_refill=skip):
                    enable = int(phase=='mac')
                    if enable:
                        for r,values in enumerate(left):
                            for c in range(len(top[0])):
                                end = max(0,min(len(b),step-r-c+1))
                                sums[r*d+c] = sum(values[q]*top[q][c] for q in range(end))
                        signature = word([(0,0,0,0,x) for x in sums],13)
                    yield ('-',0,'',False,-1),grants,response,[t,g,visit,enable,signature]
                    t += 1

    issued = -1
    for t,event in enumerate(attempt(0,0)):
        if t==p.reset:
            yield ('-',0,'',False,-1),[],None,None
            yield from attempt(t+1,1,issued)
            return
        if event[2] and event[2]['ready']:
            issued = -1
        if event[1] and p.mode:
            issued = t
        yield event


def exact(a,b):
    if type(a) is not type(b):
        return False
    if isinstance(a,list):
        return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
    return a==b


def audit(run,job,p,miss=-1,*,link=None,reverse_tie=False):
    """Check the first divergence and replay the entire faulty suffix."""
    trace = run['trace']
    flight = run['flight']
    require(flight['guard']==13 and flight['trigger']==-1 and not flight['window'],
            'unexpected arithmetic record')
    count = 0
    pending = -1
    first = None
    if miss!=-1:
        original = next((e for i,e in enumerate(schedule(job,p)) if i==miss),None)
        require(original and original[1] and original[2] and original[2]['ready'],
                'injection needs a simultaneous refill and acceptance')
        first = dict(cycle=miss,field='grant',expected=sum(1<<x[0] for x in original[1]),actual=0)
    if link is not None:
        require(miss==-1,'mixed injections')
    else:
        require(not reverse_tie and 'return_path' not in run,'unexpected link')
    plan = schedule(job,p,miss if first else None,link=link,reverse_tie=reverse_tie)
    old = drop = -1
    peak = 0
    payload = []
    cancelled = []
    def due(issue):
        return issue+link.latency[issue%len(link.latency)]

    for t,(bus,grants,reply,sample) in enumerate(plan):
        require(t<len(trace),'missing clock')
        e = trace[t]
        note = ' at clock '+str(t)
        require(exact(e['cycle'],t) and e['valid'] is (bus[0]!='-') and e['early'] is False
                and exact([e[k] for k in ('panel','offset','data','ready','target')],list(bus)),
                'bus mismatch'+note)
        if t==p.reset:
            require(exact(run['cancelled'],dict(issued=pending,suffix=0,prefix=0)),
                    'wrong cancellation')
            if link:
                old,cancelled = pending,payload
            pending = -1
        # Fill any unreserved slot after the cancelled packet becomes due.
        # Only expected grants and responses determine ownership.
        stale = None
        if old>=0 and t>p.reset and t>=due(old):
            if reverse_tie and first is None and pending>=0 and due(pending)==due(old):
                first = dict(cycle=t,field='stale',expected=1,actual=0)
            if not reply:
                stale = dict(issued=old,lanes=cancelled,ready=p.mask[t%len(p.mask)]=='1')
                if stale['ready']:
                    old,drop = -1,t
        require(('stale' in e)==(stale is not None) and exact(e.get('stale'),stale),
                'wrong stale reply'+note)
        require(('response' in e)==(reply is not None)
                and exact(e.get('response'),reply),'wrong reply'+note)
        if reply and reply['ready']:
            pending = -1
        if sample:
            require(count<len(flight['samples']) and exact(flight['samples'][count],sample),
                    'mesh sample mismatch'+note)
            count += 1
        require(('grants' in e)==bool(grants) and exact(e.get('grants',[]),grants),
                'wrong grant'+note)
        if grants and p.mode:
            pending = t
            payload = [[g[0],g[3]] for g in grants]
            peak = max(peak,1+int(old>=0))
    require(len(trace)==t+1 and count==len(flight['samples']) and pending==-1,
            'bad trace length or unfinished packet')
    if link:
        capacity = (4 if link.policy=='tagged' else 2)*min(p.banks,p.size)
        expected = dict(policy=link.policy,latency=list(link.latency),peak=peak,
                        outstanding=old,drop=drop,payload_bytes=capacity)
        require(exact(run['return_path'],expected),'wrong link accounting')
    require(('cancelled' in run)==(0<=p.reset<=t),'bad reset record')
    matched = first['cycle'] if first else t+1
    require(exact(run['advance_watch'],dict(matched=matched,first=first)),'monitor mismatch')
