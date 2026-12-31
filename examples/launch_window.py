"""Compile once on three launches, then stress the frozen policy on all phases."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.pause_revision import (BIN, PAGE, PERIOD, PHASE, compile_plans,
                                     replay, stationary, table)

ATLAS = ROOT/'launch-window.html'
TRAIN = range(PHASE-1, PHASE+2)
CUTS = range(2,65)


def embedded(path):
    return json.loads(path.read_text().split('id="data">')[1].split('</script>')[0])


def launches(rows):
    # No pause or memory change is possible before job 2 completes.
    result = []
    for phase in range(PERIOD):
        now = phase+rows[phase][3]
        result.append(now+rows[now%PERIOD][1]-phase)
    return result


def lower_bounds(warm,cut):
    """Elapsed time from the start of job 3, by phase, with three gaps left."""
    inf = 10**8
    cost = [[0]*PERIOD]+[[inf]*PERIOD for _ in range(3)]
    for j in range(64,2,-1):
        times = warm[int(j<=cut)]
        nxt = [(q+t)%PERIOD for q,t in enumerate(times)]
        # Take a gap only after this job, never beyond the last commit.
        cost = [[t+row[r] for t,r in zip(times,nxt)]
                if k==0 or j==64 else
                [t+min(row[r],2+cost[k-1][(r+2)%PERIOD]) for t,r in zip(times,nxt)]
                for k,row in enumerate(cost)]
    return cost[3]


def assess(warm,q,cut,policy):
    """Replay each distinct suffix once. Return five costs and an unseen-bin count."""
    def segment(start,end,now,plan):
        for j in range(start,end+1):
            t = warm[int(j<=cut)][now%PERIOD]
            now += t+2*(j in plan)
        return now,t
    m = policy['sample']
    at,t = segment(3,m,q,policy['fallback'])
    costs = {}
    def finish(plan):
        key = tuple(plan)
        if key not in costs:
            costs[key] = segment(m+1,64,at,plan)[0]-q
        return costs[key]
    elapsed = []
    misses = 0
    for e in range(-2,3):
        key = str((t+e)//policy['width'])
        misses += key not in policy['branches']
        elapsed.append(finish(policy['branches'].get(key,policy['fallback'])))
    return elapsed,misses,finish(policy['fallback'])


def sweep(calendars,ideal,frontier):
    # Select by training peak and then earliest sample. Never rank on test data.
    shared = min(frontier,key=lambda p:(p['peak'],p['sample']))
    old = embedded(PAGE)['revise'][12]
    warm = [[r[1] for r in c] for c in calendars]
    starts = launches(calendars[1])
    states = [(p+t)%PERIOD for p,t in enumerate(starts)]
    counts = Counter(states)
    rows = {q:dict(count=n,peaks=[-1]*4,witness=[[0,0] for _ in range(4)],
                   misses=[0,0]) for q,n in counts.items()}
    for cut in CUTS:
        optimum = lower_bounds(warm,cut)
        for i,p in enumerate(TRAIN):
            if starts[p]+optimum[states[p]] != ideal[i*63+cut-2]:
                raise AssertionError((p,cut,'reference disagreement'))
        for q,row in rows.items():
            a,ma,_ = assess(warm,q,cut,old)
            b,mb,missing = assess(warm,q,cut,shared)
            # The best shared single plan need not have the same prefix.
            now = q
            for j in range(3,65):
                now += warm[int(j<=cut)][now%PERIOD]+2*(j in shared['common'])
            for i,values in enumerate((a,b,[now-q],[missing])):
                loss = max(values)-optimum[q]
                if loss > row['peaks'][i]:
                    row['peaks'][i] = loss
                    row['witness'][i] = [cut,values.index(max(values))-2 if i<2 else 0]
            row['misses'][0] += ma
            row['misses'][1] += mb
    train = sorted({states[p] for p in TRAIN})
    for i,field in [(1,'peak'),(2,'frozen')]:
        if max(rows[q]['peaks'][i] for q in train) != shared[field]:
            raise AssertionError(field)
    return dict(warm=warm,starts=starts,classes={str(k):v for k,v in sorted(rows.items())},
                trained=train,old=old,shared=shared,curve=[p['peak'] for p in frontier])


def report(data):
    rows = data['classes']
    for name,group in [('matched',[rows[str(q)] for q in data['trained']]),
                       ('other',[r for q,r in rows.items() if int(q) not in data['trained']])]:
        counts = [sum(r['count'] for r in group if (r['peaks'][1]-r['peaks'][0])*s>0)
                  for s in (-1,1)]
        print(name,len(group),'states',sum(r['count'] for r in group),'launches',
              'peaks',list(map(max,zip(*(r['peaks'] for r in group)))),
              'lower/higher vs old',counts,'unseen reports',
              [sum(r['count']*r['misses'][i] for r in group) for i in range(2)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--emit',action='store_true')
    mode.add_argument('--audit',action='store_true')
    parser.add_argument('--phase',type=int,choices=range(PERIOD),default=2015,metavar='0..2111')
    parser.add_argument('--cut',type=int,choices=CUTS,default=15,metavar='2..64')
    parser.add_argument('--error',type=int,choices=range(-2,3),default=0)
    args = parser.parse_args()
    c = table(),stationary()
    if args.emit or args.audit:
        ideal,frontier = compile_plans(c,[(j,j,BIN,0) for j in range(3,64)],adjacent=True)
        data = sweep(c,ideal,frontier)
        if args.emit:
            print(json.dumps(data,separators=(',',':')))
        elif data != embedded(ATLAS):
            raise SystemExit('atlas differs from compiler output')
        else:
            report(data)
        return
    data = embedded(ATLAS)
    p = args.phase
    start = data['starts'][p]
    q = (p+start)%PERIOD
    ideal = start+lower_bounds(data['warm'],args.cut)[q]
    print('phase',p,'job 3 phase',q,'matched optimum',ideal)
    for key in ('old','shared'):
        elapsed,plan,t = replay(c,data[key],args.cut,args.error,direct=True,phase=p)
        print(key,'report',t,'gaps',plan,'elapsed',elapsed,'excess',elapsed-ideal)


if __name__ == '__main__':
    main()
