"""Audit one live issue in place of a predicted wait, paired with a stationary bank."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import subprocess
import sys
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.phase_drift import BINARY, CUTS, DELAYS, LOCAL, MATRIX, Hypotheses, d, events, timeline

STABLE = (9999,1)  # beyond every commit in this fixture


class Record(NamedTuple):
    commit: int
    issues: list
    takes: list
    masks: list
    conflicts: list
    probe: int
    first: list
    waits: list

    def observed(self,sensor):
        return self.issues,self.takes,self.first if sensor=='valid' else None

    def slow(self):
        return sum(f-g>24 for g,f in zip(self.issues,self.first))


def parse(line):
    v = list(map(int,line.split()))
    d.require(len(v)>=63 and 0<=v[46]<=15 and len(v)>=63+v[46],'incomplete packet history')
    j = 47+v[46]
    return Record(v[0],v[1:16],v[16:31],v[31:46],v[47:j],v[j],v[j+1:j+16],v[j+16:])


def reference(mask,delay,p,reg,cut,delta,sensor,lag,k):
    h = Hypotheses(p,sensor,lag,mask,'restart',k)
    r = timeline(mask,delay,p,None,reg,h,(cut,delta))
    return Record(r[0],r[1:16],r[16:31],h.history,h.conflicts,h.probe_clock(),h.first,r[31:])


def replay(mask,delay,p,reg,cut,delta,sensor,lag,k):
    lat = [24]*64
    lat[p] = delay
    run = d.replay(mask,lat,14,28,'all',MATRIX,registered=reg,avoid=p,sensor=sensor,
                   delayed=lag,motion=(cut,delta),recovery='restart',probe=k)
    packets = events(run)
    first = {}
    for e in run['trace']:
        if e.get('response') and e['generation']==3:
            first.setdefault(e['response']['issued'],e['cycle'])
    return Record(run['transaction']['commit_cycle'],[g for _,g,_ in packets],
                  [a for _,_,a in packets],run['learning']['masks'],run['conflicts'],
                  run.get('probe_wait',{}).get('clock',-1),[first[g] for _,g,_ in packets],
                  run['deferred_issues'])


def check_prefix(base,test,k):
    """Use only the no-probe log to predict the first allowed divergence."""
    if len(base.waits)<k:
        d.require(test==base,'probe without an opportunity')
        return
    edge = base.waits[k-1]
    n = sum(g<edge for g in base.issues)
    d.require(test.probe==edge==test.issues[n] and edge not in test.waits and
              [t for t in test.waits if t<edge]==base.waits[:k-1],'wrong override edge')
    for key in ('issues','first','takes','masks'):
        d.require(getattr(base,key)[:n]==getattr(test,key)[:n],('diverged before probe',key))
    d.require([t for t in base.conflicts if t<=edge]==[t for t in test.conflicts if t<=edge],
              'conflict prefix')


def score(c,base,test):
    c['runs'] += 1
    c['used'] += test.probe>=0
    c['wins'] += test.commit<base.commit
    c['losses'] += test.commit>base.commit
    c['saved'] += base.commit-test.commit
    c['extra_slow'] += test.slow()-base.slow()
    c['waits_saved'] += len(base.waits)-len(test.waits)


def study(job):
    mask,sensor,lag,traces = job
    counts = {(kind,k):Counter() for kind in ('fixed','moved','matched') for k in (1,2)}
    settings = list(product(DELAYS,range(64),[STABLE,*product(CUTS,(-1,1))]))
    request = ''.join(f'{mask} {delay} {p} {p} {cut} {dx}\n' for delay,p,(cut,dx) in settings)
    raw = [subprocess.check_output([BINARY,sensor,str(lag),'restart',str(k)],
                                   input=request,text=True,timeout=240).splitlines() for k in range(3)]
    d.require(all(len(v)==2*len(settings) for v in raw),'batch length')
    fixed = {}
    full = 0
    for i,lines in enumerate(zip(*raw)):
        delay,p,(cut,dx) = settings[i//2]
        reg = bool(i%2)
        case = mask,delay,p,reg,cut,dx,sensor,lag
        rows = [parse(line) for line in lines]
        stable = (cut,dx)==STABLE
        for k,r in enumerate(rows):
            d.require(r==reference(*case,k),('event mismatch',case,k))
            d.require(r.commit<STABLE[0],'stationary horizon')
            if traces and p in (0,27,59,63) and delay in (25,64) and (stable or cut==100):
                d.require(r==replay(*case,k),('trace mismatch',case,k))
                full += 1
            if k:
                check_prefix(rows[0],r,k)
                score(counts['fixed' if stable else 'moved',k],rows[0],r)
        if stable:
            fixed[reg] = rows
            continue
        control = fixed[reg]
        # Post-hoc comparison only. Neither the controller nor its probe
        # counter receives the change clock, direction or control trace.
        if (rows[0].observed(sensor)!=control[0].observed(sensor) or
                not rows[0].waits or rows[0].waits[0]<cut):
            continue
        for k in (1,2):
            a,b = rows[k],control[k]
            if a.probe<0:
                continue
            d.require(a.probe==b.probe,'unobservable change leaked')
            c = counts['matched',k]
            score(c,rows[0],a)
            c['separated'] += a.observed(sensor)!=b.observed(sensor)
            c['tradeoffs'] += a.commit<rows[0].commit and b.commit>control[0].commit
            c['fixed_cost'] += b.commit-control[0].commit
    return counts,full


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--traces',action='store_true')
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=4)
    args = parser.parse_args()
    keys = 'runs used wins losses saved extra_slow waits_saved separated tradeoffs fixed_cost'.split()
    n = full = 0
    print('sensor lag population ordinal',*keys,flush=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for sensor,lag in product(('accept','valid'),range(2)):
            results = list(pool.map(study,[(m,sensor,lag,args.traces) for m in LOCAL]))
            full += sum(t for _,t in results)
            for label in results[0][0]:
                # Counter addition would discard negative totals.
                counts = Counter()
                for part,_ in results:
                    counts.update(part[label])
                if label[0]!='matched' and label[1]==1:
                    n += 3*counts['runs']
                print(sensor,lag,*label,*(counts[key] for key in keys),flush=True)
    print(n,'timelines,',full,'complete traces')
