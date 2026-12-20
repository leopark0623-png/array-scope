"""Reproduce timing bounds with and without access to the starting phase."""
from pathlib import Path
import json
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from blind import choose, rotate, _profile
from partition import solve, _problem
from partition_study import replay, inputs
from test_model import operands

rng = random.Random(235)
JOBS = [operands(*shape,rng) for shape in [(4,2,6),(1,1,5),(5,1,4)]]
OPTS = (2,'row',2,1,0,1,'001101','010101','1')
CAPACITY, CUT, COST = 188,5,2


def experiment(binary):
    _,period,duration = _problem(JOBS,OPTS,CAPACITY,CUT,COST)
    robust = choose(JOBS,OPTS,CAPACITY,CUT,COST)
    paced = choose(JOBS,OPTS,CAPACITY,CUT,COST,max_wait=period-1)
    informed = [solve(JOBS,rotate(OPTS,i),CAPACITY,CUT,COST) for i in range(period)]
    nominal = informed[0].splits
    policies = [('Nominal',list(_profile(nominal,COST,period,duration)),0),
                ('Shared',robust.profile,0),('Paced',paced.profile,paced.wait),
                ('Phase known',informed,0)]
    rows = []
    for name,plans,wait in policies:
        runs = []
        for offset,plan in enumerate(plans):
            r = replay(binary,JOBS,rotate(OPTS,offset),CAPACITY,CUT,COST,plan,wait)
            retry = r['trace'][plan.reset+1:]
            phases = [e['phase'] for e in retry]
            runs.append(dict(cycles=plan.cycles,reset=plan.reset,splits=plan.splits,
                             prefetched=sum(len(e['data'])//2 for e in retry if e['early'] and e['ready']),
                             blocked=sum(e['valid'] and not e['ready'] for e in retry),
                             stages=phases))
        rows.append(dict(name=name,wait=wait,runs=runs))
    return rows


def outputs(binary):
    yield 'blind.txt', inputs(JOBS)
    yield 'blind.js','const comparison = '+json.dumps(experiment(binary),separators=(',',':'))+';\n'


if __name__=='__main__':
    for row in experiment(ROOT/'build/arrayscope'):
        print(row['name'],[r['cycles'] for r in row['runs']])
