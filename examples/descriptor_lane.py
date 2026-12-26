"""Factor read priority and descriptor reply bandwidth on matched synthetic jobs."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.bounded_reply import PROGRAM, MATRIX, SLOW, Capture, JobDelays, workload
from verify.diagnose import require
from verify.spill_arrivals import simulate


def grants(job):
    """All indices here are local producer edges, including reset."""
    setup = {t for t,e in enumerate(job['events']) if e[0]=='G' and e[6]}
    spill = {r[0] for r in job['returns']}
    return sorted(setup & spill)


def install(job):
    return [t for t,e in enumerate(job['events']) if e[0]=='I'][-1]


def replay(case=SLOW):
    edge,mask,old,write,read,delay = case
    args,opts = workload(edge,JobDelays(((1,old),(write,read))),mask)
    runs = [simulate(args,dict(opts,dedicated=d),Capture(1,0,delay),2,PROGRAM,p)
            for d in (False,True) for p in ('split','bounded')]
    require(all(j['c']==MATRIX for j in runs),'bad matrix')
    for shared,private in zip(runs[:2],runs[2:]):
        require(not grants(shared),'shared port collision')
        require(shared['events'][:edge+1]==private['events'][:edge+1],
                'different initial job')
        # Match ALL pre-reset requests, even those still in flight at X.
        n = sum(e[0] in ('W','R') and e[4] for e in shared['events'][:edge])
        def history(j):
            return ([r for r in j['arrivals'] if r[1]<n],
                    [r for r in j['returns'] if r[1]<n])
        require(history(shared)==history(private),'old spill timing changed')
        require(grants(private) or private==shared,'unexplained port effect')
    return runs


def sweep():
    stats = Counter()
    losses = []
    grid = product(range(38,46),('10000','100000','1000000','10000000','100000000'),
                   (1,),(1,4,9,18),(1,2),(12,64))
    for case in grid:
        runs = replay(case)
        times = [j['publication_clocks'] for j in runs]
        dates = list(map(install,runs))
        stats['cases'] += 1
        for name,j,t in zip(('ordered','bounded','dual ordered','dual bounded'),runs,times):
            stats[name] += t
            stats[name+' overlaps'] += len(grants(j))
        for label,i,k in [('shared priority',0,1),('dual priority',2,3),
                          ('ordered port',0,2),('bounded port',1,3)]:
            stats[label+(' win' if times[k]<times[i] else ' loss' if times[k]>times[i] else ' tie')] += 1
        if times[1]>times[0]:
            losses.append([case,times,dates,list(map(grants,runs[2:]))])
    return dict(stats),losses


def fence_case(delay):
    from examples.payload import experiment
    args,opts = experiment([(2,4,4,2)]*3,(35,50),tags=(2,4,1))
    a,b = opts['replace'][2][1]
    opts['replace'][2][1] = ([[-x for x in row] for row in a],b)
    # Only the first job and the last job issue stores. Keep subsequent
    # latencies at one even if the final job issues extra reads.
    opts['posted'] = ('guarded',4,(delay,32,29,30)+(1,)*12,'10000')
    return (*args[:3],44),opts


def fence(delay):
    args,opts = fence_case(delay)
    jobs = [simulate(args,dict(opts,dedicated=d),Capture(1,0,12),2,PROGRAM,'bounded')
            for d in (False,True)]
    for j in jobs:
        require(j['c']==MATRIX,'stale data contamination')
        audit_fences(j)
    require(jobs[0]['returns'][:4]==jobs[1]['returns'][:4],'old writes changed')
    return jobs


def audit_fences(job):
    # No store, including a cancelled one, may lose ownership on X.
    # Check offers against pre-edge ownership even on a retirement edge.
    busy = {}
    returns = {r[0]:r for r in job['returns'] if r[2]=='W'}
    serial = 0
    for t,e in enumerate(job['events']):
        op,pos = e[0],e[2]
        if op in ('W','R'):
            require(pos not in busy,f'clock {t} early reuse')
            if e[4]:
                if op=='W':
                    busy[pos] = serial
                serial += 1
        if op=='H' and e[5]==2:
            require(pos in busy,f'clock {t} false address hazard')
        if t in returns:
            _,tag,_,addr,*_ = returns[t]
            require(busy.pop(addr,None)==tag,f'clock {t} lost store owner')
    require(not busy,'undrained writes')


def milestone(job):
    old = next(r[0] for r in job['returns'] if r[1]==0)
    issue = next(t for t,e in enumerate(job['events']) if t>50 and e[0]=='W' and e[4])
    waits = sum(e[0]=='H' and e[5]==2 for e in job['events'][51:issue])
    return [install(job),old,issue,waits,job['publication_clocks']]


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    options = parser.parse_args()
    stats,losses = sweep()
    print(stats,flush=True)
    require(len(losses)==12 and all(t[2]==t[3] for _,t,_,_ in losses),
            'unexpected change in regressions')
    points = [[delay,*map(milestone,fence(delay))] for delay in range(32,65)]
    data = 'const descriptorLane = '+json.dumps(dict(stats=stats,losses=losses,points=points),
                                                separators=(',',':'))+';\n'
    path = ROOT/'examples'/'descriptor_lane-data.js'
    if options.write:
        path.write_text(data)
    require(path.read_text()==data,'stale descriptor lane results')
