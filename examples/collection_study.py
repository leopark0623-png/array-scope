"""Compare collection clocks at equal reply-ID budgets across two workloads."""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.reuse_study import capture, jobs, prefix, sources, table
from verify.edges import require


def cases(mesh):
    for c in jobs('transfer'):
        # Six more load clocks at each cold start. READY retains absolute phase.
        base = replace(c,extra=9,mesh=mesh,first=c.first+6*mesh,second=c.second+12*mesh)
        yield base
        yield replace(base,sharing='greedy')


def progress(case,lines):
    """Align by final-job collection ordinal, never by reusable wire identity."""
    t = 0
    collected = []
    actions = {}
    waits = Counter()
    issues = []
    for event in lines:
        op = event.split()[0]
        if op in ('tick','reset','tail'):
            t += 1
        elif t>case.second:
            if op=='collect':
                collected.append(t)
            if op=='issue':
                issues.append(t)
            if op=='wait':
                waits[event.split()[1]] += 1
            if op in ('take','drop','discard','old','hold','hold-copy'):
                actions[t] = op
    from verify.watch import workload
    tiles,_ = workload(case.mesh,2,case.shape,case.skew,case.data)
    ends = []
    total = 0
    fixed = 1  # publication
    for load,payloads,flush,store in tiles:
        total += len(payloads)
        ends.append(total-1)
        fixed += load+flush+store
    require(len(collected)==len(issues)==ends[-1]+1,'missing final-job packets')
    # Within each tile the only cycles before the last issue are issues
    # and classified waits. Then the remaining credits have to drain.
    drain = sum(collected[k]-issues[k] for k in ends)
    duration = fixed+len(issues)+sum(waits.values())+drain
    require(duration+case.second+1==int(lines[-1].split()[1]),'clock accounting')
    costs = [waits['credit'],waits['address'],waits['reuse'],drain]
    if case.depth:
        costs.append(waits['queue'])
    return collected,actions,costs


def compare(binary,mesh):
    runs = iter(capture(binary,cases(mesh)))
    totals = Counter()
    losses = []
    for c,a,_,r in runs:
        g,b,_,s = next(runs)
        require(replace(g,sharing='')==c and sources(r)==sources(s),'different inputs')
        if a is None:
            require(r[-1]==s[-1]=='unproven','admission mismatch')
            totals['rejected'] += 1
            continue
        require(b is not None and r[-1].split()[2:]==s[-1].split()[2:] and
                all(sum(l.startswith('discard ') for l in z)==2 for z in (r,s)),
                'result or copy mismatch')
        x,_,u = progress(c,r)
        y,acts,v = progress(g,s)
        costs = [j-i for i,j in zip(u,v)]
        require(sum(costs)==y[-1]-x[-1]==b-a,'delta mismatch')
        totals.update(jobs=1,reserve=a,greedy=b,win=b<a,tie=b==a,loss=b>a)
        if b<=a:
            continue
        first = next(i for i in range(len(x)) if x[i]!=y[i])
        late = next(i for i in range(len(x)) if x[i]<y[i])
        elapsed = [sum(prefix(z)) for z in (r,s)]
        losses.append(dict(input=g.line().strip(),a=a,b=b,x=x,y=y,first=first,late=late,
                           event=acts.get(x[late],'idle'),reads=elapsed,costs=costs))
        totals.update(early=y[first]<x[first],equal_reads=prefix(r)==prefix(s),
                      lost=b-a,credit=costs[0],address=costs[1],reuse=costs[2],drain=costs[3])
    require(totals['jobs']+totals['rejected']==3420,'incomplete panel')
    return totals,losses


def outputs(binary):
    panels = {}
    rows = []
    details = []
    fields = 'jobs rejected reserve greedy win tie loss early equal_reads lost credit address reuse drain'
    for label in ('dot','mesh'):
        totals,losses = compare(binary,label=='mesh')
        rows.append([label]+[totals[k] for k in fields.split()])
        panels[label] = sorted(losses,key=lambda d:d['a']-d['b'])
        for d in panels[label]:
            details.append([label,d['input'],d['a'],d['b'],*d['reads'],d['first']+1,
                            d['y'][d['first']]-d['x'][d['first']],d['late']+1,d['event'],*d['costs']])
    yield 'collection.csv',table('workload '+fields,rows)
    yield 'collection_losses.csv',table('workload input reserve greedy reads_r reads_g first delta late port credit address reuse drain',details)
    page = (ROOT/'examples/collection.template').read_text()
    yield '../collection.html',page.replace('@PANELS@',json.dumps(panels,separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    for name,data in outputs(ROOT/'build/watch'):
        path = ROOT/'examples'/name
        if args.check:
            require(path.read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            path.write_bytes(data.encode())
