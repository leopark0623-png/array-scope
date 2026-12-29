"""Check a common launch program against independently rotated packet latency."""
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dag_plan import candidates, frontier, timed_frontier
from examples.dag_check import exhaustive
from examples.plan_check import PROFILES, observe, require
from examples.selector_jitter import SPANS


def rotate(seq,n):
    return seq[n:]+seq[:n]


def inspect(k,p,stats):
    shifts = range(len(p.latency))
    phases = range(len(p.response))
    controls, streams, profiles = {}, {}, {}
    for j,i in product(shifts,phases):
        q = profiles[j,i] = replace(p,latency=rotate(p.latency,j),response=rotate(p.response,i))
        for t,name in product(range(8),('row','column')):
            seen,packets = [],[]
            result = observe(4,k,q,name,samples=t,decision_delay=1,recorded=seen,packet_log=packets)
            controls[j,i,t,name] = result,packets
            stats['fixed'] += 1
        streams[j,i] = ''.join(seen)
        require(streams[j,i]==streams[0,i],'hidden latency changed idle observations')

    def search(shift):
        trials,tables = [],[]
        for delay in (1,2,3):
            # Keep every rotation as a separate row in the heap oracle.
            histories,rows = [],[]
            for j,i,g in product(shifts if shift is None else [shift],phases,SPANS):
                histories.append(''.join(streams[j,i][t-1] for t in SPANS[g][1:]))
                rows.append([[controls[j,i,n+delay-1,a][0][0] for a in ('row','column')]
                             for n in SPANS[g]])
            best,count = exhaustive(histories,rows)
            choices = list(candidates(4,k,p,delay,gaps=(0,1),variable=True,latency_phase=shift))
            require(count==len(choices),'graph count mismatch')
            stats['candidates'] += count
            trials.append((delay,frontier(choices)))
            tables.append(best[1])
        plans = timed_frontier(trials)
        for cap in range(2,57):
            optimum = min(v for table in tables for bits,v in table.items() if bits<=cap)
            require(min(x.worst for x,r,_ in plans if r.size<=cap)==optimum,'budget mismatch')
            stats['budgets'] += 1
        return plans

    known = [search(j) for j in shifts]
    shared = search(None)
    curve = []
    for cap in range(2,57):
        def score(plans):
            return min(x.worst for x,r,_ in plans if r.size<=cap)
        costs = [score(shared),max(map(score,known))]
        require(costs[0]>=costs[1],'informed bound violated')
        if not curve or curve[-1][1:]!=costs:
            curve.append([cap,*costs])
    stats['adaptive'] += curve[-1][1]<curve[0][1]

    def replay(plan,j,i,g):
        x,r,delay = plan
        h = ''.join(streams[j,i][t-1] for t in SPANS[g][1:])
        prefix,name = x.tree.select(h)
        log,seen = [],[]
        result = observe(4,k,profiles[j,i],name,samples=len(prefix),decision_delay=delay,
                         gap=tuple(map(int,g)),program=r.bits,rom='dag',recorded=seen,packet_log=log)
        ref = controls[j,i,SPANS[g][len(prefix)]+delay-1,name]
        require((result,log)==ref and ''.join(seen)==prefix,'fixed-job disagreement')
        stats['replays'] += 1
        return result[0],prefix+name[0].upper(),log

    def image(plan):
        _,rom,delay = plan
        return [rom.bits,delay]

    rows = []
    for j in shifts:
        plans = [known[0][-1],shared[-1],known[j][-1]]
        runs = {(i,g): [replay(plan,j,i,g) for plan in plans] for i,g in product(phases,SPANS)}
        maxima = [max(r[n][0] for r in runs.values()) for n in range(3)]
        require(maxima[2]==plans[2][0].worst,'phase optimum mismatch')
        # Preserve one common input for comparison, selected by worst reuse.
        i,g = max(runs,key=lambda key:runs[key][0][0])
        selected = runs[i,g]
        left,right = [r[2] for r in selected[:2]]
        diff = next(([n,*a,*b] for n,(a,b) in enumerate(zip(left,right)) if a!=b),None)
        require(diff is not None or left==right,'unequal packet counts with matching prefix')
        rows.append(dict(maxima=maxima,phase=i,gaps=g,known=image(plans[2]),
                         witness=[r[:2] for r in selected],diff=diff))
    bounds = [max(r['maxima'][n] for r in rows) for n in range(3)]
    require(bounds[1]==shared[-1][0].worst and bounds[0]>=bounds[1],'wrong shared bound')
    stats['groups'] += 1
    stats['improved'] += bounds[0]>bounds[1]
    stats['information'] += bounds[1]>bounds[2]
    return dict(k=k,mask=p.response,latency=p.latency,shared=image(shared[-1]),rows=rows,
                bounds=bounds,curve=curve)


if __name__=='__main__':
    stats = Counter()
    cases = [inspect(k,p,stats) for k,p in product(range(1,7),PROFILES)]
    require(dict(stats)==dict(fixed=5856,candidates=192564,budgets=6270,replays=4392,
                              groups=24,improved=16,information=15,adaptive=8),
            'phase sweep changed '+str(stats))
    print(dict(stats),flush=True)
    page = ROOT/'selector-phase.html'
    before,after = page.read_text().split('const cases=')
    generated = before+'const cases='+json.dumps(cases,separators=(',',':'))+';'+after.split(';',1)[1]
    if sys.argv[1:]==['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv)==1 and page.read_text()==generated,'stale phase example')
