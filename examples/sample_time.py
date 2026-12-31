"""Compare first observation jobs with a fixed job 18 decision and three gaps."""
from collections import defaultdict
from itertools import product
from pathlib import Path
import argparse
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.pause_history import (PERIOD,TRAIN,CUTS,launches,lookup,parse,source,
                                    compile_all,stationary,table)

# Fixed before the second-switch stress test. Zero selects minimum local loss.
DESIGNS={'six':(6,0,'full'), 'tight':(15,0,'001111'),
         'bit':(11,588,'000011'), 'bins':(11,588,'full')}
STRESS=((8,16),(16,32),(24,48))


def joint(c,job):
    raw=source(c)+' '.join(str(r[3]) for r in c[0])+f'\n{job}\n'
    return subprocess.check_output([ROOT/'build/pause-frontier','--joint'],input=raw,text=True)


def compare(output):
    policies=parse(output)
    bit=[p[2][0][1] for (limit,name),p in policies.items() if limit==588 and name!='full']
    return [policies[0,'full'][2][0][0],min(bit,default=None),
            policies[588,'full'][2][0][1] if (588,'full') in policies else None]


def select(original,outputs):
    picked={'original':(6,parse(original)[588,'000011'])}
    for label,(job,cap,name) in DESIGNS.items():
        picked[label]=(job,parse(outputs[job])[cap,name])
    return picked


def calendar(c,initial,cut,back=64):
    return [c[initial ^ (cut<j<=back)] for j in range(1,65)]


def suffix(rows):
    # Solve on actual rows. Keep remaining time for 0..3 gaps at each phase.
    inf=10**8
    costs=[[0]*PERIOD]+[[inf]*PERIOD for _ in range(3)]
    for j in range(64,2,-1):
        times=[x[1] for x in rows[j-1]]
        after=[(q+t)%PERIOD for q,t in enumerate(times)]
        costs=[[t+row[q] for t,q in zip(times,after)] if j==64 or k==0 else
               [t+min(row[q],2+costs[k-1][(q+2)%PERIOD]) for t,q in zip(times,after)]
               for k,row in enumerate(costs)]
    return costs[3]


def audit(c,selected,stress=False):
    # Reuse coincident job 3 phases and equivalent noisy bins. Do not merge
    # by the compiler's job 18 suffix or discard marginal (missing) reports.
    peaks={name:[[0,0] for _ in range(4)] for name in selected}
    witnesses={}
    for initial in (0,1):
        times=launches(c[initial])
        phases={(p+t)%PERIOD:p for p,t in enumerate(times)}
        for p in TRAIN:
            phases[(p+times[p])%PERIOD]=p
        switches=STRESS if stress else [(k,64) for k in CUTS]
        for cut,back in switches:
            rows=calendar(c,initial,cut,back)
            best=suffix(rows)
            for q,p in phases.items():
                now=q
                samples={}
                for j in range(3,19):
                    samples[j]=rows[j-1][now%PERIOD][1]
                    now+=samples[j]
                losses={}
                def bins(j):
                    return {-1:None,**{(samples[j]+e)//16:e for e in range(-2,3)}}
                late=bins(18)
                for name,(job,policy) in selected.items():
                    for (a,e),(b,f) in product(bins(job).items(),late.items()):
                        plan=lookup(policy,a,b)
                        if plan not in losses:
                            end=now
                            for j in range(19,65):
                                end+=rows[j-1][end%PERIOD][1]+2*(j in plan)
                            losses[plan]=end-q-best[q]
                        drop=int(a<0)+2*(b<0)
                        peak=peaks[name][drop]
                        for scope in ((0,1) if p in TRAIN else (1,)):
                            if losses[plan]>peak[scope]:
                                peak[scope]=losses[plan]
                                witnesses[name,drop,scope]=(initial,p,cut,back,e,f,plan)
    if not stress:
        for name,(_,policy) in selected.items():
            if name!='original' and list(map(tuple,peaks[name]))!=policy[2]:
                raise AssertionError((name,peaks[name],policy[2]))
    return peaks,witnesses


def payload(c,selected,scan,normal,stress):
    designs={}
    for name,(job,(encoder,entries,_)) in selected.items():
        designs[name]=dict(job=job,encoder=encoder,plans={f'{a},{b}':plan for (a,b),plan in entries.items()},
                           peaks=normal[name],stress=stress[name])
    return json.dumps(dict(designs=designs,scan=scan,starts=[launches(cal) for cal in c],
                           warm=[[r[1] for r in cal] for cal in c]),separators=(',',':'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emit',action='store_true',help='generate the offline dataset')
    args=parser.parse_args()
    c=table(),stationary()
    outputs={j:joint(c,j) for j in range(3,18)}
    scan=[compare(outputs[j]) for j in range(3,18)]
    selected=select(compile_all(c),outputs)
    normal,_=audit(c,selected)
    stress,witness=audit(c,selected,True)
    dataset=payload(c,selected,scan,normal,stress)
    if args.emit:
        print(dataset)
        return
    page=(ROOT/'sample-time.html').read_text()
    if page.split('id="data">')[1].split('</script>')[0]!=dataset:
        raise SystemExit('stale demo data')
    print('Job, minimum local, best bit and full-bin peaks at local cap 588')
    for j,row in enumerate(scan,3):
        print(j,*row)
    for name in selected:
        print(name,'design',normal[name],'two switches',stress[name],
              'stress witness (order, phase, cut, return, errors, plan)',witness[name,0,1])


if __name__=='__main__':
    main()
