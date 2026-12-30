"""Compare permanent disable and evidence replay after one phase change."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.learn_phase import BINARY, LOCAL, MATRIX, Hypotheses, d, events, timeline

CUTS = (100,188,203,300,398)
DELAYS = (25,32,63,64)
RULES = ('disable','restart')


def reference(mask,delay,p,reg,cut,delta,sensor,lag,rule,hint=None):
    h = Hypotheses(p if hint is None else hint,sensor,lag,mask,rule)
    row = timeline(mask,delay,p,None,reg,h,(cut,delta))
    return row[:31]+h.history+[len(h.conflicts)]+h.conflicts+row[31:]


def replay(mask,delay,p,reg,cut,delta,sensor,lag,rule,hint=None):
    lat = [24]*64
    lat[p] = delay
    options = dict(avoid=p if hint is None else hint,sensor=sensor,delayed=lag,recovery=rule) if rule else {}
    run = d.replay(mask,lat,14,28,'all',MATRIX,registered=reg,motion=(cut,delta),**options)
    rows = events(run)
    result = [run['transaction']['commit_cycle'],*[g for _,g,_ in rows],*[a for _,_,a in rows]]
    if rule:
        result.extend(run['learning']['masks'])
        result.extend([len(run['conflicts']),*run['conflicts'],*run['deferred_issues']])
    return result


def sweep(args):
    mask,sensor,lag,full,wide = args
    settings = list(product(range(25,65) if wide else DELAYS,range(64),CUTS,(-1,1)))
    request = ''.join(f'{mask} {delay} {p} {p} {cut} {delta}\n' for delay,p,cut,delta in settings)
    rows = [subprocess.check_output([BINARY,sensor,str(lag),rule],input=request,text=True,
                                    timeout=480).splitlines() for rule in RULES]
    d.require(all(len(r)==2*len(settings) for r in rows),'batch size')
    counts = Counter()
    for n,pair in enumerate(zip(*rows)):
        delay,p,cut,delta = settings[n//2]
        reg = bool(n%2)
        case = mask,delay,p,reg,cut,delta,sensor,lag
        base = timeline(mask,delay,p,-1,reg,motion=(cut,delta))
        sample = full and delay in (25,63,64) and p in (0,13,27,63) and cut==100
        if sample:
            d.require(base==replay(*case,None),('immediate',case))
            counts['traces'] += 1
        lines = [list(map(int,row.split())) for row in pair]
        for rule,line in zip(RULES,lines):
            d.require(line==reference(*case,rule),('calendar',case,rule,line))
            if sample:
                d.require(line==replay(*case,rule),('trace',case,rule))
                counts['traces'] += 1
            counts[rule+'_loss'] += line[0]>base[0]
            counts[rule+'_gain'] += line[0]<base[0]
            counts[rule+'_waits'] += len(line)-47-line[46]
        a,b = lines
        d.require(a[46] or a==b,('diverged before conflict',case))
        counts['pairs'] += 1
        counts['conflict'] += bool(a[46])
        counts['blind_loss'] += not a[46] and a[0]>base[0]
        counts['earlier'] += b[0]<a[0]
        counts['later'] += b[0]>a[0]
        counts['saved'] += a[0]-b[0]
    return counts


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=4)
    parser.add_argument('--traces',action='store_true')
    parser.add_argument('--wide',action='store_true',help='all 40 service delays')
    args = parser.parse_args()
    keys = 'pairs conflict earlier later saved disable_gain disable_loss restart_gain restart_loss blind_loss disable_waits restart_waits traces'.split()
    print('sensor lag',*keys,flush=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for sensor,lag in product(('accept','valid'),(0,1)):
            jobs = [(m,sensor,lag,args.traces,args.wide) for m in LOCAL]
            total = sum(pool.map(sweep,jobs),Counter())
            print(sensor,lag,*(total[k] for k in keys),flush=True)
