"""Compare acceptance evidence, first VALID and a deliberately naive control."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.phase_wait import BINARY, KEYS, LOCAL, MATRIX, d, events, timeline
from verify.phase_learning import Hypotheses

MODES = [('accept',0),('valid',0),('accept',1),('valid',1),('naive',0)]


def reference(mask,delay,phase,hint,reg,sensor,lag):
    belief = Hypotheses(hint,sensor,lag,mask)
    line = timeline(mask,delay,phase,None,reg,belief)
    return line[:31]+belief.history+line[31:]


def replay(mask,delay,phase,hint,reg,sensor,lag):
    lat = [24]*64
    lat[phase] = delay
    run = d.replay(mask,lat,14,28,'all',MATRIX,registered=reg,avoid=hint,sensor=sensor,delayed=lag)
    rows = events(run)
    return [run['transaction']['commit_cycle'],*[g for _,g,_ in rows],
            *[a for _,_,a in rows],*run['learning']['masks'],*run['deferred_issues']]


def group(task):
    mask,sensor,lag,full = task
    settings = [(delay,p,shift) for delay,p in KEYS for shift in (-1,0,1)]
    request = ''.join(f'{mask} {delay} {p} {(p+shift)%64}\n' for delay,p,shift in settings)
    rows = subprocess.check_output([BINARY,sensor,str(lag)],input=request,text=True,
                                   timeout=360).splitlines()
    d.require(len(rows)==2*len(settings),'wrong batch length')
    totals = [[0]*6 for _ in range(3)]
    count = 0
    for n,line in enumerate(rows):
        delay,p,shift = settings[n//2]
        reg = bool(n%2)
        case = mask,delay,p,(p+shift)%64,reg,sensor,lag
        got = list(map(int,line.split()))
        d.require(got==reference(*case),('event mismatch',case,got))
        if full and delay in (25,64) and p in (0,11,13,27,35,51,63):
            d.require(got==replay(*case),('edge replay',case))
            count += 1
        base = timeline(mask,delay,p,-1,reg)[0]
        floor = timeline(mask,delay,p,p,reg)[0]
        if sensor!='naive':
            d.require(all(m & (1<<(1-shift)) for m in got[31:46]),('lost phase',case))
            d.require(floor<=got[0]<=base,('bound',case))
        stats = totals[shift+1]
        stats[0] += got[0]<base
        stats[1] += got[0]>base
        stats[2] += base-got[0]
        stats[3] += len(got)-46
        stats[4] += got[45]==0
        stats[5] += got[0]-floor
    return totals,count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=3)
    parser.add_argument('--traces',action='store_true')
    args = parser.parse_args()
    edges = 0
    print('sensor lag error wins losses net_saved waits empty gap_to_exact',flush=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for sensor,lag in MODES:
            results = list(pool.map(group,[(m,sensor,lag,args.traces) for m in LOCAL]))
            edges += sum(n for _,n in results)
            for i in range(3):
                cols = zip(*(r[i] for r,_ in results))
                print(sensor,lag,i-1,*map(sum,cols),flush=True)
    print(len(LOCAL)*len(KEYS)*6*len(MODES),'timelines,',edges,'complete traces')


if __name__=='__main__':
    main()
