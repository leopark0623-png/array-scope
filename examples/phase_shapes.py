"""Directed transfer test on rectangular workloads outside the 15-grant fixture."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.panel_restart import grant
from examples.phase_hint import MASKS, MODES, SLOW, STABLE, d, events

SHAPES = ((1,4,3),(4,3,4),(5,3,3),(3,4,5))


def operands(m,k,n):
    return ([[((i*47+j*37)%256)-128 for j in range(k)] for i in range(m)],
            [[127-((i*79+j*23)%256) for j in range(n)] for i in range(k)])


def packets(run):
    # On a MAC edge the trace step describes the consuming diagonal.
    # Elastic refill there issues operands for the next diagonal.
    return [(tile,step+int(run['trace'][g]['phase']=='mac'),lanes)
            for (tile,step,lanes),g,_ in events(run)]


def check(job,mask,reg,lag,delay,step):
    # Target the first grant after discard. This deliberately oversamples
    # confirmation and cannot estimate its frequency in an application.
    a = grant(4,('10',mask),d.DEMO,job,0)+1
    b = grant(4,('10',mask),d.DEMO,job,a)+1
    rows = d.predict(job,4,mask,[24]*64,a,b,'all','elastic',reg)[0]
    g = next(e['cycle'] for e in rows if e.get('grants') and e['generation']==3)
    hint = g%64
    lat = [24]*64
    lat[hint] = delay
    runs = [d.replay(mask,lat,a,b,'all',job,registered=reg,avoid=hint,sensor='accept',
                     delayed=lag,motion=step,recovery='restart',probe=m) for m in MODES]
    logs = list(map(events,runs))
    expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*job[1])] for row in job[0]]
    for run,log in zip(runs,logs):
        d.require(run['c']==expected and log[0][1]==g,'product or issue')
        d.require(packets(run)==packets(runs[0]),'packet order')
    commits = [r['transaction']['commit_cycle'] for r in runs]
    d.require(logs[2]==logs[1] and commits[2]==commits[1],'confirmed probe mismatch')
    return len(logs[0]),runs[2]['probe_wait']['clock']>=0,commits[0]-commits[2]


def sweep(shape):
    job = operands(*shape)
    c = Counter()
    sizes = set()
    for mask,reg,lag,delay,step in product(MASKS,(False,True),(0,1),SLOW,(STABLE,(97,1),(97,-1))):
        n,used,gain = check(job,mask,reg,lag,delay,step)
        sizes.add(n)
        c['cases'] += 1
        c['probes'] += used
        c['wins'] += gain>0
        c['losses'] += gain<0
        c['saved'] += gain
        c['worst'] = max(c['worst'],-gain)
        if step==STABLE:
            c['fixed'] += gain
    return shape,sorted(sizes),dict(c)


if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as pool:
        for row in pool.map(sweep,SHAPES):
            print(*row,flush=True)
