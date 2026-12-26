"""Hold two trace words fixed and separate reader ID pressure from storage."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.payload import experiment
from examples.reply_burst import (Capture, JobDelays, PROGRAM, MATRIX, audit_fences,
                                  check_waits, require, simulate, workload)
from verify.trace_budget import account

LAYOUTS = ((1,1,2),(2,0,2),(2,0,3),(2,0,4))


def chain():
    args,opts = experiment([(2,4,4,2)]*4,(35,50,70),tags=(2,4,1))
    a,b = opts['replace'][2][-1]
    opts['replace'][2][-1] = ([[-v for v in row] for row in a],b)
    opts.update(posted=('guarded',4,(32,32,29,30)+(1,)*12,'10000'),reply_burst=2)
    return (*args[:3],44),opts


def measure(source,cfg):
    args,opts = source
    job = simulate(args,opts,cfg,2,PROGRAM,'bounded')
    require(job['c']==MATRIX,'incorrect product')
    audit_fences(job)
    if opts.get('reply_burst'):
        check_waits(job,opts['reply_burst'])
    return job,account(job,cfg)


def replay(resets=(62,),first=24,retry=64,ready='1'):
    source = chain()
    return [measure(source,Capture(w,s,first,retry,ready,resets,n))[1]
            for w,s,n in LAYOUTS]


def compare(stats,a,b):
    for field in ('publish','joint'):
        delta = b[field]-a[field]
        stats[field+(' faster' if delta<0 else ' slower' if delta>0 else ' tied')] += 1
        stats[field+' delta'] += delta


def storage():
    grid = product(range(38,46),range(5,10),(1,4,9,18),(1,2),(12,64))
    totals = [Counter(),Counter()]
    for edge,period,write,read,delay in grid:
        args,opts = workload(edge,JobDelays(((1,1),(write,read))),'1'+'0'*(period-1))
        for stats,mode in zip(totals,({},dict(reply_burst=2))):
            source = args,dict(opts,**mode)
            (a,x),(b,y) = [measure(source,Capture(w,s,delay)) for w,s,_ in LAYOUTS[:2]]
            require(x['holds']==y['holds']==0 and a['events']==b['events']
                    and a['arrivals']==b['arrivals'] and a['returns']==b['returns'],
                    'producer changed with two records')
            compare(stats,x,y)
    return totals


def sweep(prefix,edges,first,retry):
    stats = [Counter() for _ in LAYOUTS[1:]]
    rows = []
    for t in edges:
        jobs = replay((*prefix,t),first,retry)
        for counts,a,b in zip(stats,jobs,jobs[1:]):
            compare(counts,a,b)
        # Show the ID and record number of every issue after the last reset.
        row = []
        for j in jobs:
            issued = [i for i in j['issues'] if i[0]>t]
            row.append([j['publish'],j['joint'],j['holds'],j['ids'],j['stale'],issued])
        rows.append([t,*row])
    return dict(prefix=prefix,first=first,retry=retry,stats=stats,rows=rows)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    options = parser.parse_args()
    series = [sweep((),range(40,105),24,64),sweep((62,),range(63,111),24,64),
              sweep((43,61),range(62,141),48,128)]
    for group in series:
        print(group['stats'],flush=True)
    grid = storage()
    print(grid,flush=True)
    data = dict(grid=grid,series=series)
    path = ROOT/'examples'/'trace_budget-data.js'
    encoded = 'const traceBudget = '+json.dumps(data,separators=(',',':'))+';\n'
    if options.write:
        path.write_text(encoded)
    require(path.read_text()==encoded,'stale trace budget data')
