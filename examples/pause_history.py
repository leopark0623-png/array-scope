"""Compile noisy history policies, freeze them and replay two switch directions."""
from itertools import product
from pathlib import Path
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.pause_frontier import (PERIOD, TRAIN, CUTS, launches, lower_bounds,
                                     table, stationary, batch)

# Fix the threshold before testing the reverse calendar. The first label is
# the constant encoding, equivalent to discarding the earlier sample.
MODES=('000000','000011','full')
DROPS=('both valid','job 6 missing','job 18 missing','both missing')


def source(c):
    return ''.join(f'{x[1]} {y[1]} {y[3]}\n' for x,y in zip(*c,strict=True))


def compile_all(c):
    return subprocess.check_output([ROOT/'build/pause-frontier','--history'],
                                   input=source(c),text=True)


def parse(text):
    result={}
    for line in text.splitlines():
        cap,n,*row=map(int,line.split())
        encoder=dict(zip(row[:2*n:2],row[1:2*n:2]))
        rest=row[2*n:]
        peaks=list(zip(rest[:8:2],rest[1:8:2]))
        entries={tuple(rest[i:i+2]):tuple(rest[i+2:i+5]) for i in range(8,len(rest),5)}
        name=''.join(map(str,encoder.values())) or 'full'
        if (n not in (0,6) or n and list(encoder)!=list(range(55,61))
            or len(rest)!=8+5*len(entries) or (cap,name) in result):
            raise ValueError('invalid history table')
        result[cap,name]=encoder,entries,peaks
    return result


def lookup(policy,a,b):
    encoder,entries,_=policy
    x=encoder.get(a,-1) if encoder else a
    for key in ((x,b),(-1,b),(x,-1),(-1,-1)):
        if key in entries:
            return entries[key]
    raise ValueError('no fallback')


def scenarios(c,initial):
    starts=launches(c[initial])
    # Keep one representative per job 3 phase, preferring local launches.
    representatives={(p+t)%PERIOD:p for p,t in enumerate(starts)}
    for p in TRAIN:
        representatives[(p+starts[p])%PERIOD]=p
    warm=[[r[1] for r in cal] for cal in (c[1-initial],c[initial])]
    for cut in CUTS:
        best=lower_bounds(warm,cut)
        rows=batch(c,initial,cut)
        for q,p in representatives.items():
            now=q
            for j in range(2,18):
                t=rows[j][now%PERIOD][1]
                now+=t
                if j==5:
                    early=t
            yield p,cut,rows,now,q+best[q],early,t


def sweep(c,policies,initial):
    # Precompute all choices independently of the C++ search. Reuse the
    # elapsed time of equal triples even when many encoders request them.
    labels=list(policies)
    peaks={label:[(0,0)]*4 for label in labels}
    witnesses={}
    cache={}
    def decisions(a,b):
        if (a,b) not in cache:
            groups={}
            for label in labels:
                plan=lookup(policies[label],a,b)
                groups.setdefault(plan,[]).append(label)
            cache[a,b]=groups
        return cache[a,b]

    def errors(t):
        return {-1:None,**{(t+e)//16:e for e in range(-2,3)}}

    for p,cut,rows,start,ideal,u,v in scenarios(c,initial):
        costs={}
        for (a,e),(b,f) in product(errors(u).items(),errors(v).items()):
            drop=(a<0)+2*(b<0)
            for plan,group in decisions(a,b).items():
                if plan not in costs:
                    now=start
                    for j in range(18,64):
                        now+=rows[j][now%PERIOD][1]+2*(j+1 in plan)
                    costs[plan]=now-ideal
                loss=costs[plan]
                for label in group:
                    local,full=peaks[label][drop]
                    if loss>full:
                        witnesses[label,drop]=(p,cut,e,f,plan)
                    peaks[label][drop]=(max(local,loss) if p in TRAIN else local,max(full,loss))
    return peaks,witnesses


def audit(c,policies):
    peaks,_=sweep(c,policies,1)
    for label,(_,_,expected) in policies.items():
        if peaks[label]!=expected:
            raise AssertionError((label,peaks[label],expected))
    frozen={k:v for k,v in policies.items() if k[1] in MODES}
    reverse,witness=sweep(c,frozen,0)
    return reverse,witness


def playback(c,policies,reverse):
    profiles={}
    for label in sorted(reverse):
        cap,name=label
        _,entries,peaks=policies[label]
        profiles[f'{cap}-{name}']=dict(plans={f'{a},{b}':plan for (a,b),plan in entries.items()},
                                       peaks=[reverse[label],peaks])
    return json.dumps(dict(profiles=profiles,starts=[launches(cal) for cal in c],
                           warm=[[r[1] for r in cal] for cal in c]),separators=(',',':'))


if __name__=='__main__':
    calendars=table(),stationary()
    compiled=parse(compile_all(calendars))
    reverse,witness=audit(calendars,compiled)
    if sys.argv[1:]==['--emit']:
        print(playback(calendars,compiled,reverse))
        sys.exit()
    print('Checked',len(compiled),'policies. Peak pairs are local and full excess clocks.')
    print('Order:',', '.join(DROPS))
    for label in sorted(reverse):
        _,entries,peaks=compiled[label]
        joint=[v for (a,b),v in entries.items() if a>=0 and b>=0]
        print(label,'joint rows / distinct plans',len(joint),len(set(joint)))
        print('  design ',peaks)
        print('  reverse',reverse[label], 'peak at',witness[label,0])
