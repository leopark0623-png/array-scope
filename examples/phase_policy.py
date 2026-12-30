"""Freeze the first-wait decision on one grid and audit a disjoint timing grid."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.phase_probe import (BINARY, CUTS, DELAYS, LOCAL, STABLE, check_prefix,
                                  d, parse, reference, replay)
from verify.phase_learning import PROBE_KEYS, probe_key

CAL = (tuple(LOCAL),DELAYS,CUTS)
TEST = (('0111111','1110011','101110111','001101111','11100111011','11111111000',
         '1111010111101','1011110011111'),(26,33,47,62),(119,171,244,321,411))


def evidence(row,hint,reg,mask,lag):
    """Truncate the baseline at the first decision before looking at outcomes."""
    t = row.waits[0]
    grants = tuple(g for g in row.issues if g<t)
    pairs = tuple(zip(grants,row.takes))
    d.require(len(pairs)==len(grants) and all(u<=t for _,u in pairs),'outstanding grant')
    horizon = t-lag
    completed = tuple(pair for pair in pairs if pair[1]<=horizon)
    ready = (mask*(1+horizon//len(mask)))[:horizon+1]
    prefix = hint,reg,t,grants,completed,ready
    return prefix,probe_key(t,hint,reg,lag,pairs)


def ceilings(groups):
    # Both numbers use labels after the run. Only the second must make
    # the same choice on every occurrence of an identical prefix.
    return (len(groups),sum(min(v)<0<max(v) for v in groups.values()),
            sum(max(0,x) for v in groups.values() for x in v),
            sum(max(0,sum(v)) for v in groups.values()))


def study(job):
    mask,delays,cuts,lag,trace = job
    settings = list(product(delays,range(64),[STABLE,*product(cuts,(-1,1))]))
    request = ''.join(f'{mask} {delay} {p} {p} {cut} {dx}\n' for delay,p,(cut,dx) in settings)
    raw = [subprocess.check_output([BINARY,'accept',str(lag),'restart',k],
                                   input=request,text=True,timeout=240).splitlines()
           for k in ('0','1','adaptive')]
    d.require(all(len(v)==2*len(settings) for v in raw),'batch length')
    counts, scores, groups = Counter(),Counter(),defaultdict(list)
    best, worst = (0,None),(0,None)
    for i,lines in enumerate(zip(*raw)):
        delay,p,(cut,dx) = settings[i//2]
        reg = bool(i%2)
        case = mask,delay,p,reg,cut,dx,'accept',lag
        base,force,actual = map(parse,lines)
        for k,r in enumerate((base,force)):
            d.require(r==reference(*case,k) and r.commit<STABLE[0],('baseline',case,k))
        check_prefix(base,force,1)
        expected = base
        if base.waits:
            prefix,key = evidence(base,p,reg,mask,lag)
            gain = base.commit-force.commit
            groups[prefix].append(gain)
            scores[key] += gain
            if key in PROBE_KEYS:
                expected = force
        d.require(actual==expected,('policy mismatch',case,expected,actual))
        if trace and (actual.probe>=0 or (p in (0,27,63) and cut in (cuts[0],STABLE[0]))):
            d.require(actual==replay(*case,'adaptive'),('trace mismatch',case))
            counts['full'] += 1
        gain = base.commit-actual.commit
        witness = (*case,actual.probe,base.commit,actual.commit)
        if gain>best[0]:
            best = gain,witness
        if gain<worst[0]:
            worst = gain,witness
        counts['cases'] += 1
        counts['base'] += base.commit
        counts['eligible'] += bool(base.waits)
        counts['forced'] += base.commit-force.commit
        counts['chosen'] += actual.probe>=0
        counts['wins'] += gain>0
        counts['losses'] += gain<0
        counts['saved'] += gain
        if (cut,dx)==STABLE:
            counts['fixed_eligible'] += bool(base.waits)
            counts['fixed_chosen'] += actual.probe>=0
            counts['fixed_saved'] += gain
            counts['fixed_forced'] += base.commit-force.commit
    return counts,scores,groups,best,worst


def report(pool,grid,lag,trace):
    masks,delays,cuts = grid
    counts,scores,groups = Counter(),Counter(),defaultdict(list)
    jobs = [(m,delays,cuts,lag,trace) for m in masks]
    parts = list(pool.map(study,jobs))
    for c,s,g,_,_ in parts:
        counts.update(c)
        scores.update(s)
        for k,v in g.items():
            groups[k].extend(v)
    if grid==CAL:
        d.require({k for k,v in scores.items() if v>0}=={k for k in PROBE_KEYS if k[0]==lag},
                  'frozen rule differs from calibration')
    print('calibration' if grid==CAL else 'held-out','lag',lag,dict(counts),flush=True)
    print('prefixes, opposite signs, hindsight, grouped',*ceilings(groups))
    print('net clocks by mask',[(m,r[0]['saved']) for m,r in zip(masks,parts)])
    print('best',max((r[3] for r in parts),key=lambda w:w[0]),
          'worst',min((r[4] for r in parts),key=lambda w:w[0]),flush=True)
    return counts


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--traces',action='store_true')
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=4)
    args = parser.parse_args()
    rows = []
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for grid in (CAL,TEST):
            a,b = [report(pool,grid,lag,args.traces) for lag in (0,1)]
            print('lag 1 minus lag 0 total commit clocks',
                  'baseline',b['base']-a['base'],
                  'adaptive',b['base']-b['saved']-a['base']+a['saved'],flush=True)
            rows.extend((a,b))
    print(sum(3*r['cases'] for r in rows),'timelines,',sum(r['full'] for r in rows),'complete traces')
