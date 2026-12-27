"""Optimize worst peer turnaround at a fixed joint deadline."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.shared_deadline import (ARRIVALS, MASKS, REQUESTS, RESPONSES, baseline,
                                      decode, finish, replay, require, windows)

DATA = ROOT/'examples/dual_limits-data.js'
DESIGNS = [(1,q,r) for q,r in product(REQUESTS,RESPONSES)] + [(2,*MASKS)]


def starts(depth, q):
    # At most 71 clocks for one slot or 65 for two. Eight reads need
    # at least 48 or 25 clocks respectively, even with both ports open.
    stop = 54 + (71-48 if depth==1 else 65-25)
    return [s for s in range(stop+1) if q[s%3]=='1']


def evaluate(case):
    depth,q,r,start,audit = case
    count = 0
    joint = peer = None
    for phase,line in zip(range(5),windows(start,(q,r),depth=depth),strict=True):
        raw,summary = line.split('|')
        end,a,b = map(int,summary.split())
        edges = tuple(t for t in (a,b) if t>=0)
        peak = 0
        seen = False
        for resets,time in decode(raw):
            count += 1
            if joint is None or time>joint[0]:
                joint = [time,phase,*resets]
            if resets==edges:
                seen = True
                require(end<=time,'invalid peer end')
            if audit:
                j,p = finish(start,phase,resets,(q,r),depth)
                if j!=time:
                    raise ValueError((case,phase,resets,j,time))
                peak = max(peak,p)
        require(seen and (not audit or peak==end),'invalid peer maximum')
        if peer is None or end>peer[0]:
            peer = [end,phase,*edges]
    for target,index in [(joint,0),(peer,1)]:
        value,phase,*edges = target
        result = finish(start,phase,tuple(edges),(q,r),depth)
        require(result[index]==value,'calendar witness mismatch')
    return [start,joint,peer,count]


def sweep(workers):
    jobs = [(d,q,r,s,False) for d,q,r in DESIGNS for s in starts(d,q)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = iter(pool.map(evaluate,jobs))
        return [[d,q,r,[next(rows) for _ in starts(d,q)]] for d,q,r in DESIGNS]


def policy(rows, limit):
    """Scan backwards. The suffix winner minimizes absolute peer completion."""
    if type(limit) is not int or limit<1:
        raise ValueError('invalid joint limit')
    result = [None]*len(ARRIVALS)
    best = None
    k = len(rows)
    for t in reversed(ARRIVALS):
        while k and rows[k-1][0]>=t:
            k -= 1
            s,j,p,_ = rows[k]
            if j[0]<=limit and (best is None or p[0]<=best[2][0]):
                best = rows[k]
        result[t] = best
    return result


def bound(row):
    return 71 if row[0]==1 else 65


def budget(design, limit):
    table = policy(design[3],limit)
    if None in table:
        return None
    peak = max(row[2][0]-t for t,row in enumerate(table))
    return peak if peak<=bound(design) else None


def report(data):
    for cap in range(144,150):
        for depth in (1,2):
            options = [(budget(d,cap),d[1],d[2]) for d in data if d[0]==depth]
            print(cap,depth,min((o for o in options if o[0] is not None),default='outside search budget'))


def validate(data):
    require([tuple(d[:3]) for d in data]==DESIGNS,'bad design list')
    for depth,q,r,rows in data:
        require([row[0] for row in rows]==starts(depth,q),'incomplete start set')
        for limit in range(144,150):
            table = policy(rows,limit)
            for t,choice in enumerate(table):
                feasible = [v for v in rows if v[0]>=t and v[1][0]<=limit]
                best = min(feasible,key=lambda v:(v[2][0]-t,v[0]),default=None)
                require(choice==best,'suffix search mismatch')
    return data


def verify_witnesses(data):
    src = baseline()
    total = 0
    for depth,q,r,rows in data:
        for s,j,p,count in rows:
            for phase,*edges in sorted({tuple(j[1:]),tuple(p[1:])}):
                run = replay(src,s,phase,tuple(edges),(q,r),depth=depth)
                for key,target in [('joint',j),('peer',p)]:
                    require(run[key]<=target[0] and
                            ([phase,*edges]!=target[1:] or run[key]==target[0]),
                            'full replay mismatch')
                total += 1
    print(total,'full model witnesses')


def audit(data,workers):
    # Check every prefix used by the published policies at the original
    # masks, including every two-slot start even if never selected.
    jobs,expected = [],[]
    for d,q,r,rows in data:
        if (q,r)!=MASKS:
            continue
        used = {v[0] for limit in range(146,150) for v in policy(rows,limit) if v}
        for row in rows:
            if d==2 or row[0] in used:
                jobs.append((d,q,r,row[0],True))
                expected.append(row)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        require(list(pool.map(evaluate,jobs))==expected,'audit mismatch')
    print(len(jobs),'starts,',sum(v[3] for v in expected),'calendar comparisons')


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--workers',type=int,choices=range(1,9),default=4)
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--write',action='store_true')
    group.add_argument('--audit',action='store_true')
    group.add_argument('--replay',nargs=6,metavar=('DEPTH','REQ','RET','LIMIT','ARRIVAL','METRIC'))
    args = cli.parse_args()
    prefix = 'const dualLimits = '
    if args.replay or args.audit:
        data = validate(json.loads(DATA.read_text(encoding='utf8').removeprefix(prefix).removesuffix(';\n')))
        if args.audit:
            audit(data,args.workers)
        else:
            depth,q,r,limit,t,metric = args.replay
            try:
                depth,limit,t = map(int,(depth,limit,t))
                design = data[DESIGNS.index((depth,q,r))]
                if t not in ARRIVALS or limit not in range(144,150) or metric not in ('joint','peer'):
                    raise ValueError('invalid replay')
                choice = policy(design[3],limit)[t]
                if not choice or choice[2][0]-t>bound(design):
                    raise ValueError('no start within the search budget')
            except ValueError as e:
                cli.error(str(e))
            start,j,p,_ = choice
            value,phase,*edges = j if metric=='joint' else p
            run = replay(baseline(),start,phase,tuple(edges),(q,r),depth=depth)
            require(run[metric]==value,'unexpected witness')
            print(json.dumps(dict(arrival=t,start=start,phase=phase,resets=edges,
                                  turnaround=run['peer']-t,**run),indent=2))
    else:
        data = validate(sweep(args.workers))
        print(sum(row[3] for *_,rows in data for row in rows),'reader runs')
        verify_witnesses(data)
        report(data)
        content = prefix+json.dumps(data,separators=(',',':'))+';\n'
        if args.write:
            DATA.write_text(content,encoding='utf8')
        require(DATA.read_text(encoding='utf8')==content,'stale dual deadline data')
