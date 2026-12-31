"""Audit frozen pause plans at every job boundary and replay individual failures."""
import argparse
from csv import DictReader
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.pause_transfer import (FIXED, PERIOD, contract, controller, flight,
                                     integer, stationary, table)

NAMES = ('compact','guarded','fixed')
PAGE = ROOT/'calendar-switch.html'


def batch(calendars, initial, cut):
    integer(initial,0,1,'initial')
    integer(cut,1,64,'cut')
    return [calendars[initial ^ (j >= cut)] for j in range(64)]


def forward(rows,p,delayed):
    """Minimize elapsed clocks by merging identical phase and spent budget."""
    contract(p,64,delayed)
    states = {(p,0):(0,())}
    for j,row in enumerate(rows):
        nxt = {}
        for (q,k),(elapsed,path) in states.items():
            for pause in ((0,1) if j and k<3 else (0,)):
                t = elapsed+2*pause+row[(q+2*pause)%PERIOD][3 if delayed and not j else 1]
                key = (p+t)%PERIOD,k+pause
                item = t,path+((j,) if pause else ())
                if key not in nxt or item < nxt[key]:
                    nxt[key] = item
        states = nxt
    return min(v for (_,k),v in states.items() if k==3)


def timeline(rows,p,delayed,plan,verify=None):
    contract(p,64,delayed)
    if len(plan)!=3 or not 1 <= plan[0] < plan[1] < plan[2] < 64:
        raise ValueError('three increasing boundaries required')
    for j in plan:
        integer(j,1,63,'boundary')
    now = p
    times = []
    for j,row in enumerate(rows):
        if j in plan:
            now += 2
        cold = delayed and j==0
        t = row[now%PERIOD][3 if cold else 1]
        if verify is not None:
            moving = row is verify[0]
            actual = flight(now,8 if cold else 0,'progress',moving)
            if len(actual['trace']) != t:
                raise AssertionError((j+1,now,t))
        times.append((now,t,now+t-1))
        now += t
    return times


def observe(rows,p,d,e,f):
    contract(p,64,d)
    for value in (e,f):
        integer(value,-2,2,'sensor offset')
    t = rows[0][p][3 if d else 1]
    u = rows[1][(p+t)%PERIOD][1]
    _,compact,guarded = next(controller([(t+e,u+f)],compare=True))
    return (t,u),(compact,guarded,FIXED)


def replay(calendars,initial,cut,p,d,e=0,f=0,direct=False):
    rows = batch(calendars,initial,cut)
    readings,plans = observe(rows,p,d,e,f)
    optimum,path = forward(rows,p,d)
    traces = [timeline(rows,p,d,s,calendars if direct else None) for s in (*plans,path)]
    elapsed = [r[-1][-1]+1-p for r in traces]
    if min(elapsed)!=optimum or elapsed[-1]!=optimum:
        raise AssertionError('replay and oracle disagree')
    # Hold the plan fixed even when changing job two would change the observation.
    base = timeline(batch(calendars,initial,64),p,d,plans[1])
    divergence = next((j+1 for j,(a,b) in enumerate(zip(traces[1],base)) if a!=b),None)
    if direct and divergence:
        j = divergence-1
        start,duration,_ = base[j]
        if len(flight(start,0,'progress',initial==0)['trace']) != duration:
            raise AssertionError('unchanged reference differs')
    return dict(actual=readings,plans=(*plans,path),elapsed=elapsed,
                losses=[t-optimum for t in elapsed[:3]],first_change=divergence,
                changed_job=traces[1][divergence-1] if divergence else None,
                original_job=base[divergence-1] if divergence else None)


def ambiguity(calendars):
    """Compare two futures using the same earliest legal pause for both oracles."""
    worlds = [batch(calendars,1,n) for n in (2,64)]
    def cost(rows,plan):
        now = 2016+rows[0][2016][3]
        for j in range(1,64):
            if j in plan:
                now += 2
            now += rows[j][now%PERIOD][1]
        return now-2016
    scores = [(cost(worlds[0],s),cost(worlds[1],s),s)
              for s in combinations(range(3,64),3)]
    a = min(v[0] for v in scores)
    b = min(v[1] for v in scores)
    common = min((max(x-a,y-b),s,x-a,y-b) for x,y,s in scores)
    return len(scores),a,b,common


def sweep(calendars):
    raw = ''.join(f'{r[1]} {r[3]}\n' for rows in calendars for r in rows)
    out = subprocess.check_output([ROOT/'build/calendar-switch'],input=raw,text=True)
    return [tuple(map(int,r.values())) for r in DictReader(out.splitlines())]


def payload(calendars,results):
    # Sample each coarse bin at one representative reading. Include the fallback.
    calls = [(64*x,16*y) for x in range(13,16) for y in range(55,61)]
    plans = [v[1:] for v in controller(calls,compare=True)]
    return json.dumps(dict(rows=[[[r[1],r[3]] for r in rows] for rows in calendars],
                           plans=plans,stats=results),separators=(',',':'))


def audit(calendars):
    results = sweep(calendars)
    embedded = PAGE.read_text().split('<script id="capture" type="application/json">')[1].split('</script>')[0]
    if len(results)!=384 or embedded!=payload(calendars,results):
        raise AssertionError('page differs from current sweep')
    # Independently recover all three peak witnesses for each boundary.
    for initial,n,i,total,peak,above,worse,p,d,e,f in results:
        rows = batch(calendars,initial,n)
        plan = observe(rows,p,bool(d),e,f)[1][i]
        best = forward(rows,p,bool(d))[0]
        if timeline(rows,p,bool(d),plan)[-1][-1]+1-p-best != peak:
            raise AssertionError((initial,n,i,p,d,e,f))
    for i,name in enumerate(NAMES):
        cuts = [v for v in results if v[2]==i and v[1]<64]
        print(name,'peak',max(r[4] for r in cuts),'above 1248',sum(r[5] for r in cuts),
              'slower than fixed',sum(r[6] for r in cuts))
    print('All 384 witnesses matched forward search')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit',action='store_true')
    parser.add_argument('--emit',action='store_true')
    parser.add_argument('--stationary-first',action='store_true')
    parser.add_argument('--cut',type=int,default=48)
    parser.add_argument('--phase',type=int,default=1054)
    parser.add_argument('--warm',action='store_true')
    parser.add_argument('--offsets',type=int,nargs=2,default=(0,0))
    args = parser.parse_args()
    calendars = table(),stationary()
    if args.emit:
        print(payload(calendars,sweep(calendars)))
    elif args.audit:
        audit(calendars)
    else:
        result = replay(calendars,int(args.stationary_first),args.cut,args.phase,
                        not args.warm,*args.offsets,direct=True)
        print(json.dumps(result,indent=2))
