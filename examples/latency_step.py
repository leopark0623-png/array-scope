"""Find every distinct single phase change for the 4x4 shared launch rule."""
import argparse
from bisect import bisect_left
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.plan_check import PROFILES, observe, require
from examples.selector_phase import rotate
from corner_plan import estimate


def profile(j,i):
    p = PROFILES[2]
    return replace(p,latency=rotate(p.latency,j),response=rotate(p.response,i))


def flight(p,step=None):
    log = []
    cost = observe(4,5,p,'column',program='01',rom='dag',decision_delay=1,
                   packet_log=log,latency_step=step)
    return cost,log


def predict(p,step):
    events = []
    cost = estimate(4,5,'column',p,decision_delay=1,latency_step=step,events=events)
    return cost, [e[1:] for e in events if e[0]=='packet']


def inspect(j,i,stats):
    p = profile(j,i)
    base,log = flight(p)
    stats['baseline'] += 1
    grants = [a for a,_ in log]
    require(len(grants)==58 and grants==sorted(set(grants)),'bad grant schedule')
    rows = []
    # A change after the last grant cannot alter an outstanding packet.
    # All earlier changes first affect the next baseline grant (inclusive).
    for shift in (1,2,3):
        runs,entries = [],[]
        for n,cut in enumerate(grants+[grants[-1]+1]):
            cost,changed = flight(p,(cut,shift))
            stats['replays'] += 1
            require(len(changed)==len(log) and changed[:n]==log[:n],'packet retimed')
            if n<len(log):
                require(changed[n][0]==cut,'first affected grant moved')
            else:
                require(cost==base,'tail step moved completion')
            runs.append((cost,changed))
            diff = next((m for m in range(n,len(log)) if changed[m]!=log[m]),None)
            if diff is None:
                entries.append([cost[0]])
            else:
                require(changed[diff][0]==log[diff][0],'grant moved before acceptance')
                entries.append([cost[0],diff,changed[diff][1]])
        # Check the partition against every clock, even between grants.
        for t in range(base[0]+1):
            actual = runs[bisect_left(grants,t)]
            require(predict(p,(t,shift))==actual,f'cut mismatch {j} {i} {t} {shift}')
            stats['clocks'] += 1
            stats['over'] += actual[0][0]>628
        rows.append(entries)
    return dict(j=j,i=i,base=base[0],log=log,rows=rows)


def sweep():
    stats = Counter()
    cases = [inspect(j,i,stats) for j,i in product(range(4),range(5))]
    stats['worst'] = max(x[0] for c in cases for row in c['rows'] for x in row)
    require(max(c['base'] for c in cases)==628 and stats['worst']==658,'bound changed')
    require(dict(stats)==dict(baseline=20,replays=3540,clocks=35928,over=3146,worst=658),
            'coverage changed '+str(stats))
    return stats,cases


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='regenerate the offline sweep')
    parser.add_argument('--replay',nargs=4,type=int,metavar=('LATENCY','READY','SHIFT','CLOCK'))
    args = parser.parse_args()
    if args.replay is not None:
        j,i,s,t = args.replay
        if not (0<=j<4 and 0<=i<5 and 1<=s<=3 and 0<=t<=10**9):
            parser.error('expected rotations 0..3 and 0..4, shift 1..3, clock 0..1000000000')
        if args.write:
            parser.error('choose replay or regeneration')
        cost,log = flight(profile(j,i),(t,s))
        print(json.dumps(dict(cycles=cost[0],packets=log)))
    else:
        stats,cases = sweep()
        print(dict(stats),flush=True)
        page = ROOT/'latency-step.html'
        before,after = page.read_text().split('const cases=')
        generated = before+'const cases='+json.dumps(cases,separators=(',',':'))+';'+after.split(';',1)[1]
        if args.write:
            page.write_text(generated)
        else:
            require(page.read_text()==generated,'stale latency step example')
