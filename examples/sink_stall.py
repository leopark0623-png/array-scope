"""Admission bounds with one missed peer handshake and variable latency."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.latency_jitter import (BINARY, DATA as JITTER, MASKS, STARTS, baseline,
                                     decode, delays, finish, policy, replay, require, windows)

DATA = ROOT/'examples/sink_stall-data.js'
PREFIX = 'const sinkStall = '


def merged(case,mode="--stall"):
    start,limit = case
    query = ''.join(f'{start} {phase} {limit}\n' for phase in range(5))
    result = subprocess.run([BINARY,mode],input=query,text=True,
                            capture_output=True,check=True)
    rows = [list(map(int,line.split())) for line in result.stdout.splitlines()]
    require(len(rows)==5 and all(len(r)==13 and min(r[10:])>0 for r in rows),'bad sweep')
    return rows


def direct(case,duration=1,output=False,second=None):
    start,mask,pause = case
    values = []
    for line in windows(start,MASKS,depth=2,delays=delays(mask),pause=pause,
                        duration=duration,output=output,second=second):
        raw,summary = line.split('|')
        times = [end for _,end in decode(raw)]
        values.append((max(times),int(summary.split()[0]),len(times)))
    return values


def audit(workers):
    # Use fixed stimuli throughout each run, without state merging.
    total = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for start,limit in [(21,8),(24,1),(0,0),(93,0)]:
            masks = [m for m in range(256) if m.bit_count()<=limit]
            group = list(pool.map(direct,product([start],masks,range(-1,8))))
            for phase,r in enumerate(merged((start,limit))):
                checks = [row[phase] for row in group]
                expected = max(v[0] for v in checks),max(v[1] for v in checks),sum(v[2] for v in checks)
                require((r[0],r[5],r[10])==expected,'unmerged mismatch')
                total += r[10]
            print(start,limit,total,'cumulative unmerged runs',flush=True)


def verify(src,start,phase,edges,mask,pause,duration=1,output=False,second=None,*,stretch=False, onset=None):
    """Match the event calendar against a full split-K run."""
    log = {}
    latency = delays(mask)
    j,p = finish(start,phase,edges,MASKS,2,delays=latency,pause=pause,log=log,
                 duration=duration,extra=output,second=second,stretch=stretch,onset=onset)
    # The full model accepts periodic input. Pick a period with no other
    # low edge outside the burst at any offer, then check all transfers.
    held = []
    ready = '1'
    if pause>=0:
        for index,length in [(pause,duration)]+([second] if second else []):
            end = log['accepted'][index]
            held.extend(range(end-length,end))
        for period in range(32,1,-1):
            low = {t%period for t in held}
            if all(t%period not in low for t in log['accepted']):
                ready = ''.join('0' if t in low else '1' for t in range(period))
                break
        require(ready!='1','cannot encode effective stalls')
    run = replay(src,start,phase,edges,depth=2,delays=latency,ready=ready,output=output,stretch=stretch,onset=onset)
    if not held:
        run.update(accepted=run['returns'],held=[])
    require(run['held']==held and (j,p)==(run['joint'],run['peer'])
            and all(run[k]==v for k,v in log.items()),'split-K transfer mismatch')
    return dict(start=start,phase=phase,resets=list(edges),delays=list(latency),**run)


def sweep(workers):
    src = baseline()
    prior = json.loads(JITTER.read_text().split(' = ')[1][:-2])[-1]
    table = []
    visits = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for start,rows in zip(STARTS,pool.map(merged,product(STARTS,[8])),strict=True):
            extrema = [[],[]]
            for phase,r in enumerate(rows):
                visits += r[11]
                for k in (0,1):
                    end,a,b,mask,pause = r[5*k:5*k+5]
                    require((a==b==-1 or (0<=a<r[0] and (b==-1 or a<b<r[0]))),'reset')
                    edges = tuple(i for i in (a,b) if i>=0)
                    run = verify(src,start,phase,edges,mask,pause)
                    require(run[('joint','peer')[k]]==end,'peak mismatch')
                    extrema[k].append([end,phase,mask,pause,*edges])
            table.append([start,*(max(items,key=lambda x:x[0]) for items in extrema),
                          sum(r[10] for r in rows)])
    selected = policy(table,147)
    require(all(row and row[2][0]-t<=65 for t,row in enumerate(selected)),'infeasible')
    old = prior['starts']
    safe = [row[0] for row in selected]
    print(sum(row[3] for row in table),'histories represented by',visits,'state visits')
    for name,starts in [('original',old),('protected',safe)]:
        for traffic,grid in [('ready',prior['rows']),('one stall allowed',table)]:
            lookup = {s:(j[0],p[0]) for s,j,p,_ in grid}
            times = [(lookup[s][0],lookup[s][1]-t) for t,s in enumerate(starts)]
            print(name,traffic,'joint',max(j for j,p in times),'peer',max(p for j,p in times),
                  'misses',sum(j>147 or p>65 for j,p in times))
    # Hold everything except acceptance position and admission constant.
    cases = [[verify(src,s,1,(47,102),133,i) for i in range(-1,8)]
             for s in (old[21],safe[21])]
    return dict(old=old,safe=safe,rows=table,cases=cases)


def load():
    return json.loads(DATA.read_text().removeprefix(PREFIX).removesuffix(';\n'))


def worst(data,design,t,metric):
    if design not in ('old','safe') or type(t) is not int or not 0<=t<=54 or metric not in ('joint','peer'):
        raise ValueError('expected old or safe, arrival 0-54 and joint or peer')
    s = data[design][t]
    row = data['rows'][STARTS.index(s)]
    end,phase,mask,pause,*edges = row[1 if metric=='joint' else 2]
    run = verify(baseline(),s,phase,tuple(edges),mask,pause)
    require(run[metric]==end,'witness mismatch')
    return dict(arrival=t,turnaround=run['peer']-t,**run)


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--workers',type=int,choices=range(1,9),default=4)
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--write',action='store_true')
    group.add_argument('--audit',action='store_true')
    group.add_argument('--replay',nargs=3,metavar=('TABLE','ARRIVAL','METRIC'))
    if (args:=cli.parse_args()).audit:
        audit(args.workers)
    elif args.replay:
        design,t,metric = args.replay
        try:
            print(json.dumps(worst(load(),design,int(t),metric),indent=2))
        except ValueError as error:
            cli.error(str(error))
    else:
        content = PREFIX+json.dumps(sweep(args.workers),separators=(',',':'))+';\n'
        if args.write:
            DATA.write_text(content)
        else:
            require(DATA.read_text()==content,'stale stall results')
