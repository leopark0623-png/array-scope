"""Predict per-diagonal issue, service and retirement with unbounded identities."""
import heapq
import json
import subprocess

from . import late
from .edges import expected, require


def encode(case):
    d,bits,ready,jobs = case
    return late.encode(d,bits,ready,[(t,','.join(map(str,pattern)),a,b)
                                     for t,pattern,a,b in jobs])


def reference(case,depth,consume):
    d,bits,ready,jobs = case
    period = 1<<bits
    trace,epochs,queue = [],[],[]
    finish = None
    bypasses = 0
    for owner,(reset,delays,a,b) in enumerate(jobs):
        h,k,w = len(a),len(b),len(b[0])
        count = k+max(h,w)-1
        length = k+h+w-2
        stop = jobs[owner+1][0] if owner+1<len(jobs) else None
        # Full logical indices never wrap. Physical locations are derived
        # only when serializing the expected trace.
        sent,arrived,enables = [],set(),[]
        retired = 0
        while len(trace)!=stop and (retired<length or queue):
            t = len(trace)
            require((t+1)*d*d<=200000,'too long')
            clearing = t==reset
            action = 'reset' if clearing else 'idle'
            offer = tag = slot = issue = retire = -1
            if queue and queue[0][0]<=t:
                _,offer,source,index = queue[0]
                tag = source%period
                slot = index%depth
                if not clearing:
                    if ready[t%len(ready)]=='0':
                        action = 'hold'
                    else:
                        heapq.heappop(queue)
                        if source!=owner:
                            action = 'drop'
                        else:
                            action = 'take'
                            require(retired<=index<len(sent) and index not in arrived,'bad identity')
                            bypasses += int(index!=retired and retired not in arrived)
                            arrived.add(index)
            gap = int(bool(arrived) and retired not in arrived)
            advance = guard = 0
            if not clearing:
                if consume[t%len(consume)]=='1' and (retired in arrived or count<=retired<length):
                    if retired<count:
                        retire = sent[retired]
                        arrived.remove(retired)
                    retired += 1
                    advance = 1
                enables.append(str(advance))
                if retired==length and finish is None:
                    require(stop is None,'reset after completion')
                    finish = t
                if len(sent)<min(retired+depth,count):
                    guard = int(any(source!=owner and (owner-source)%period==0
                                    for _,_,source,_ in queue))
                    if not guard:
                        issue = len(sent)
                        sent.append(t)
                        heapq.heappush(queue,(t+delays[issue%len(delays)],t,owner,issue))
            ring = [[-1,0] for _ in range(depth)]
            for i in range(retired,len(sent)):
                require(ring[i%depth][0]<0,'slot collision')
                ring[i%depth] = [sent[i],int(i in arrived)]
            require(len(queue)+len(arrived)<=period*depth,'credit overflow')
            trace.append(dict(epoch=owner,issue=issue,offer=offer,tag=tag,slot=slot,action=action,
                              advance=advance,guard=guard,live=len(queue),ring=ring,retire=retire,gap=gap))
        epochs.append(dict(a=a,b=b,enable=''.join(enables)))
    frames = expected(dict(size=d,epochs=epochs))
    next(frames)
    for row in trace:
        epoch,_,_,cells = next(frames)
        require(row['epoch']==epoch,'reset alignment')
        row['cells'] = cells
    require(next(frames,None) is None,'extra reference edge')
    c = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    buffered = [sum(bit for _,bit in row['ring']) for row in trace]
    return dict(trace=trace,finish=finish,quiet=len(trace)-1,c=c,depth=depth,
                peak=max(e['live'] for e in trace),waits=sum(e['guard'] for e in trace),
                dropped=sum(e['action']=='drop' for e in trace),overtakes=bypasses,
                resident_peak=max(e['live']+n for e,n in zip(trace,buffered)),
                buffered_peak=max(buffered),gap_clocks=sum(e['gap'] for e in trace))


def check(run,case,depth,consume):
    ref = reference(case,depth,consume)
    for t,(seen,want) in enumerate(zip(run['trace'],ref['trace'])):
        require(seen==want,f'wrong reservation, response or mesh state at clock {t}')
    require(len(run['trace'])==len(ref['trace']),'wrong capture length')
    require(run==ref,'wrong result or accounting')


def simulate(case,depth,consume='1',binary=None):
    raw = subprocess.check_output([binary or late.EXE,'--window',str(depth),consume],
                                  input=encode(case),text=True,timeout=10)
    run = json.loads(raw)
    check(run,case,depth,consume)
    return run
