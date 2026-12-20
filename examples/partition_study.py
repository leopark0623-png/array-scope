"""Reproduce the comparison and replay each winning layout in C++."""
import json
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from partition import solve
from test_model import operands
from verify.retention import check
from retain_study import flags, inputs

_rng = random.Random(138)
JOBS = [operands(*shape,_rng) for shape in [(8,4,4),(2,4,12),(2,4,14)]]
OPTS = (2,'row',2,2,0,0,'100','1','01')
CUT = 82


def command(opts,splits,cost,reset,capacity):
    d,order,_,width,_,*rest = opts
    slots,stage = splits[0]
    local = (d,order,slots,width,stage,*rest)
    later = ','.join(f'{l}:{s}' for l,s in splits[1:])
    return local,flags(local,reset)+['--capacity',str(capacity),'--later-splits',later,
                                     '--switch-cost',str(cost)]


def replay(binary,jobs,opts,capacity,cut,cost,plan,wait=0):
    local,args = command(opts,plan.splits,cost,plan.reset,capacity)
    if wait:
        args.extend(['--retry-wait',str(wait)])
    run = json.loads(subprocess.check_output([binary,*args],input=inputs(jobs),text=True,timeout=15))
    check(run,jobs,local,plan.reset,plan.splits,cost,wait)
    edge = run['trace'][plan.reset-1]
    if (run['stats']['cycles']!=plan.cycles or run['transaction']['discarded_bytes']!=cut
            or edge['panel']!='C' or not edge['ready'] or edge['generation']!=1
            or sum(e['phase']=='switch' for e in run['trace'])!=cost*plan.switches):
        raise ValueError('winner failed C++ replay')
    return run


def summarize(run):
    trace = run['trace']
    first = next(e['cycle']+1 for e in trace if e['visible']==0)
    return dict(cycles=len(trace),first=first,reset=run['reset_at'],
                discarded=run['transaction']['discarded_bytes'],
                output=run['transaction']['committed_bytes'],
                reads=run['stats']['read_bytes'],writes=run['stats']['write_bytes'],
                switches=[sum(e['phase']=='switch' and e['generation']==g for e in trace)
                          for g in (1,2)],splits=run['splits'])


def experiment(binary,budget,cost,fixed):
    plan = solve(JOBS,OPTS,budget,CUT,cost,fixed)
    run = replay(binary,JOBS,OPTS,budget,CUT,cost,plan)
    return summarize(run)


def outputs(binary):
    yield 'partition.txt',inputs(JOBS)
    studies = []
    for budget in (263,264,266,268):
        base = experiment(binary,budget,0,True)
        rows = []
        for cost in range(25):
            best = experiment(binary,budget,cost,False)
            # Control: replay the winning layout at the fixed plan's reset.
            local,args = command(OPTS,best['splits'],cost,base['reset'],budget)
            raw = subprocess.check_output([binary,*args],input=inputs(JOBS),text=True,timeout=15)
            control = json.loads(raw)
            check(control,JOBS,local,base['reset'],best['splits'],cost)
            rows.append([best,summarize(control)])
        studies.append(dict(budget=budget,fixed=base,rows=rows))
    yield 'partition.js','const study = '+json.dumps(studies,separators=(',',':'))+';\n'


if __name__=='__main__':
    for budget in range(256,271):
        for fixed in (True,False):
            print(budget,'fixed' if fixed else 'flexible',experiment(ROOT/'build/arrayscope',budget,3,fixed))
