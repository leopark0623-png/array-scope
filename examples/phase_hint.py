"""Stress a frozen probe rule when the initial slow phase can miss its hint."""
import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.phase_policy import PROBE_KEYS, ceilings, evidence
from examples.phase_probe import (BINARY, MATRIX, STABLE, Hypotheses, Record, check_prefix,
                                  d, events, parse, timeline)

MASKS = ('111110101110','0011101111111','01101111111101','111100101111111',
         '1011110100110111','11111101110001011','111110110110100111','1111110111110110101')
SLOW = (27,38,53,61)
STEPS = (35,97,176,258,375)
MODES = (0,'adaptive','guarded')


def reference(mask,delay,p,hint,reg,cut,dx,lag,k):
    h = Hypotheses(hint,'accept',lag,mask,'restart',k)
    r = timeline(mask,delay,p,None,reg,h,(cut,dx))
    return Record(r[0],r[1:16],r[16:31],h.history,h.conflicts,h.probe_clock(),h.first,r[31:])


def replay(mask,delay,p,hint,reg,cut,dx,lag,mode):
    lat = [24]*64
    lat[p] = delay
    run = d.replay(mask,lat,14,28,'all',MATRIX,registered=reg,avoid=hint,sensor='accept',
                   delayed=lag,motion=(cut,dx),recovery='restart',probe=mode)
    packets = events(run)
    first = {}
    for e in run['trace']:
        if e.get('response') and e['generation']==3:
            first.setdefault(e['response']['issued'],e['cycle'])
    return Record(run['transaction']['commit_cycle'],[g for _,g,_ in packets],
                  [a for _,_,a in packets],run['learning']['masks'],run['conflicts'],
                  run.get('probe_wait',{}).get('clock',-1),[first[g] for _,g,_ in packets],
                  run['deferred_issues'])


def confirmed(prefix):
    hint,_,_,_,pairs,ready = prefix
    if not pairs:
        return False
    g,u = pairs[0]
    return g%64==hint and '1' in ready[g+24:u]


def compare(case):
    mask,_,_,hint,reg,_,_,lag = case
    base = reference(*case,0)
    if not base.waits:
        return (base,base,base),None,None
    prefix,key = evidence(base,hint,reg,mask,lag)
    force = reference(*case,1)
    check_prefix(base,force,1)
    adaptive = force if key in PROBE_KEYS else base
    guarded = adaptive if confirmed(prefix) else base
    return (base,adaptive,guarded),prefix,base.commit-force.commit


def score(c,a,b,fixed):
    gain = a.commit-b.commit
    c['runs'] += 1
    c['used'] += b.probe>=0
    c['wins'] += gain>0
    c['losses'] += gain<0
    c['saved'] += gain
    if fixed:
        c['fixed'] += gain


def study(job):
    mask,lag,traces = job
    settings = list(product(SLOW,range(64),(-1,0,1),[STABLE,*product(STEPS,(-1,1))]))
    request = ''.join(f'{mask} {delay} {p} {(p+e)%64} {cut} {dx}\n'
                      for delay,p,e,(cut,dx) in settings)
    raw = [subprocess.check_output([BINARY,'accept',str(lag),'restart',str(mode)],
                                   input=request,text=True,timeout=360).splitlines() for mode in MODES]
    d.require(all(len(v)==2*len(settings) for v in raw),'batch length')
    stats = {(e,m):Counter() for e in (-1,0,1) for m in MODES[1:]}
    groups,examples = defaultdict(list),defaultdict(dict)
    full = 0
    extrema = {}
    for i,lines in enumerate(zip(*raw)):
        delay,p,e,(cut,dx) = settings[i//2]
        case = mask,delay,p,(p+e)%64,bool(i%2),cut,dx,lag
        rows,prefix,gain = compare(case)
        a,b,c = rows
        d.require(tuple(map(parse,lines))==rows,('timeline',case))
        d.require(max(r.commit for r in rows)<STABLE[0],'stationary control')
        if traces and (b.probe>=0 or (p in (0,63) and delay==61 and cut==35)):
            for mode,r in zip(MODES,rows):
                d.require(replay(*case,mode)==r,('full trace',case,mode))
                full += 1
        if prefix is not None:
            groups[prefix].append(gain)
            if b.probe>=0 and gain:
                examples[prefix].setdefault((e==0,gain>0),(case,b.probe,a.commit,b.commit))
        for mode,row in zip(MODES[1:],rows[1:]):
            score(stats[e,mode],a,row,(cut,dx)==STABLE)
            diff = a.commit-row.commit
            for label,sign in (('win',1),('loss',-1)):
                k = mode,label
                if diff*sign>extrema.get(k,(0,))[0]:
                    extrema[k] = diff*sign,case,row.probe,a.commit,row.commit
    twins = [(v[True,True],v[False,False]) for v in examples.values()
             if (True,True) in v and (False,False) in v]
    return stats,groups,full,extrema,twins


def report(parts):
    groups = defaultdict(list)
    for _,g,_,_,_ in parts:
        for prefix,gains in g.items():
            groups[prefix].extend(gains)
    print('histories, mixed, clairvoyant, grouped',*ceilings(groups))
    for k in parts[0][0]:
        counts = Counter()
        for stats,_,_,_,_ in parts:
            counts.update(stats[k])
        print(*k,dict(counts))
    for k in product(MODES[1:],('win','loss')):
        print(*k,max((r[3].get(k,(0,)) for r in parts),key=lambda x:x[0]))
    twins = [pair for r in parts for pair in r[4]]
    print('matched histories with a centered win and offset loss',len(twins),twins[:1],flush=True)
    return sum(r[2] for r in parts)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-page',action='store_true')
    parser.add_argument('--traces',action='store_true')
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=4)
    args = parser.parse_args()
    totals = []
    full = n = 0
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for lag in (0,1):
            print('lag',lag,flush=True)
            parts = list(pool.map(study,[(m,lag,args.traces) for m in MASKS]))
            full += report(parts)
            totals.append([[sum(r[0][e,m]['saved'] for r in parts) for e in (-1,0,1)]
                           for m in MODES[1:]])
            n += sum(r[0][e,'adaptive']['runs'] for r in parts for e in (-1,0,1))
    if args.audit_page:
        page = (ROOT/'phase-drift.html').read_text()
        d.require('const hintTotals='+json.dumps(totals,separators=(',',':'))+';' in page,
                  'stale hint chart')
    print(n*len(MODES),'timelines,',full,'full traces')
