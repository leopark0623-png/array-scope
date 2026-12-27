"""Synthesize a start table without observing future memory latency."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.dual_deadline import (DATA as FIXED, MASKS, baseline, decode, finish,
                                    policy, replay, require, starts, windows)

BINARY = ROOT/'build/jitter-search'
DATA = ROOT/'examples/latency_jitter-data.js'
STARTS = starts(2,MASKS[0])
LIMITS = (0,1,8)


def delays(mask):
    if type(mask) is not int or not 0<=mask<256:
        raise ValueError('expected an eight-bit mask')
    return tuple(5+((mask>>i)&1) for i in range(8))


def search(case):
    s,n = case
    query = ''.join(f'{s} {p} {n}\n' for p in range(5))
    out = subprocess.run([BINARY],input=query,text=True,capture_output=True,check=True)
    rows = []
    for phase,line in zip(range(5),out.stdout.splitlines(),strict=True):
        v = list(map(int,line.split()))
        require(len(v)==11 and min(v[8:])>0,'invalid statistics')
        for k in (0,4):
            end,a,b,mask = v[k:k+4]
            require(mask.bit_count()<=n and ((a==-1 and b==-1) or
                    (0<=a<v[0] and (b==-1 or a<b<v[0]))),'invalid history')
            edges = tuple(t for t in (a,b) if t>=0)
            result = finish(s,phase,edges,MASKS,2,delays=delays(mask))
            require(result[k//4]==end,'calendar mismatch')
        rows.append(v)
    return rows


def direct(case):
    """Unmerged enumeration with fixed delays supplied before each run."""
    s,mask = case
    result = []
    for line in windows(s,MASKS,depth=2,delays=delays(mask)):
        raw,summary = line.split('|')
        times = [v for _,v in decode(raw)]
        result.append((max(times),int(summary.split()[0]),len(times)))
    return result


def audit(workers):
    total = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for n,subset in [(1,STARTS),(8,(47,48))]:
            masks = [m for m in range(256) if m.bit_count()<=n]
            results = iter(pool.map(direct,product(subset,masks)))
            for start in subset:
                group = [next(results) for _ in masks]
                for phase,v in enumerate(search((start,n))):
                    checks = [row[phase] for row in group]
                    expected = (max(r[0] for r in checks),max(r[1] for r in checks),
                                sum(r[2] for r in checks))
                    require((v[0],v[4],v[8])==expected,'unmerged search mismatch')
                    total += v[8]
    print(total,'unmerged executions checked by phase for both maxima and count')


def witness(rows,k):
    phase = max(range(5),key=lambda p:rows[p][k])
    end,a,b,mask = rows[phase][k:k+4]
    return [end,phase,mask,*[t for t in (a,b) if t>=0]]


def check_run(src,start,w,k):
    end,phase,mask,*edges = w
    run = replay(src,start,phase,tuple(edges),depth=2,delays=delays(mask))
    require(run[k]==end,'split-K witness mismatch')
    return run


def sweep(workers):
    src = baseline()
    fixed = json.loads(FIXED.read_text().split(' = ')[1][:-2])[-1]
    require(fixed[:3]==[2,*MASKS],'wrong baseline')
    data = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results = iter(pool.map(search,((s,n) for n in LIMITS for s in STARTS)))
        for n in LIMITS:
            table = []
            visits = 0
            for i,s in enumerate(STARTS):
                rows = next(results)
                j,p = witness(rows,0),witness(rows,4)
                count = sum(v[8] for v in rows)
                visits += sum(v[9] for v in rows)
                if n==0:
                    old = fixed[3][i]
                    require((s,j[0],p[0],count)==(old[0],old[1][0],old[2][0],old[3]),
                            'nominal regression')
                check_run(src,s,j,'joint')
                check_run(src,s,p,'peer')
                table.append([s,j,p,count])
            chosen = policy(table,147)
            require(all(v and v[0]>=t and v[2][0]-t<=65
                        for t,v in enumerate(chosen)),'infeasible table')
            data.append(dict(limit=n,rows=table,starts=[v[0] for v in chosen]))
            print(n,sum(v[3] for v in table),'histories,',visits,'state visits')
    for design in data:
        for traffic in data:
            rows = {v[0]:v for v in traffic['rows']}
            pairs = [(rows[s][1][0],rows[s][2][0]-t) for t,s in enumerate(design['starts'])]
            print('design',design['limit'],'traffic',traffic['limit'],
                  'joint',max(j for j,_ in pairs),'peer',max(p for _,p in pairs),
                  'late arrivals',sum(j>147 or p>65 for j,p in pairs))
    return data


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--workers',type=int,choices=range(1,9),default=4)
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--collision',action='store_true')
    group.add_argument('--audit',action='store_true')
    group.add_argument('--write',action='store_true')
    group.add_argument('--replay',nargs=4,metavar=('DESIGN','TRAFFIC','ARRIVAL','METRIC'))
    args = cli.parse_args()
    prefix = 'const latencyJitter = '
    if args.collision:
        src = baseline()
        for s,mask in product((47,48),(0,64,255)):
            run = replay(src,s,3,(13,84),depth=2,delays=delays(mask))
            require((run['joint'],run['peer'])==finish(s,3,(13,84),MASKS,2,
                                                        delays=delays(mask)),'collision')
            print(json.dumps(dict(start=s,delays=delays(mask),**run)))
    elif args.audit:
        audit(args.workers)
    elif args.replay:
        try:
            d,n,t = map(int,args.replay[:3])
            metric = args.replay[3]
            if d not in LIMITS or n not in LIMITS or not 0<=t<=54 or metric not in ('joint','peer'):
                raise ValueError('choose design and traffic from 0, 1, 8, arrival 0-54 and joint or peer')
        except ValueError as exc:
            cli.error(str(exc))
        data = json.loads(DATA.read_text().removeprefix(prefix).removesuffix(';\n'))
        start = data[LIMITS.index(d)]['starts'][t]
        row = data[LIMITS.index(n)]['rows'][STARTS.index(start)]
        w = row[1 if metric=='joint' else 2]
        run = check_run(baseline(),start,w,metric)
        print(json.dumps(dict(arrival=t,start=start,phase=w[1],delays=delays(w[2]),
                              resets=w[3:],turnaround=run['peer']-t,**run),indent=2))
    else:
        content = prefix+json.dumps(sweep(args.workers),separators=(',',':'))+';\n'
        if args.write:
            DATA.write_text(content,encoding='utf8')
        require(DATA.read_text(encoding='utf8')==content,'stale jitter data')
