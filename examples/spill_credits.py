"""Compare spill issue limits with the same matrix layout and return schedule."""
from collections import Counter
from itertools import product
from pathlib import Path
import argparse
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.spill_arrivals import PATTERNS, workload
from verify.coupled import BINARY, Capture
from verify.diagnose import require
from verify.spill_arrivals import simulate
from verify.posted import LogicalDelays

PROGRAM = Path(os.environ.get('COUPLED_BINARY',BINARY))
POLICIES = ('strict','recycle','resize')
MATRIX = [-96,39,-54,-14,-54,39,-96,35]


def compare_case(edge,delays,mask,latency,stage):
    cfg = Capture(1,stage,latency)
    args,opts = workload(edge,delays,mask)
    base = simulate(args,opts,cfg,4,PROGRAM)
    require(base['c']==MATRIX,'wrong baseline')
    rows = []
    for depth in range(1,4):
        for policy in POLICIES:
            if policy=='resize':
                small,options = workload(edge,delays,mask,depth)
                job = simulate(small,options,cfg,depth,PROGRAM)
            else:
                job = simulate(args,opts,cfg,depth,PROGRAM,policy)
            require(job['c']==MATRIX and max(job['backlog'])<=job['peak']<=depth,
                    'matrix or bound mismatch')
            require(job['resets']==1,'missing reset')
            rows.append([job['publication_clocks'],max(job['backlog']),job['completed'],
                         sum(e[0]=='H' and e[5]==4 for e in job['events'])])
    return [base['publication_clocks'],max(base['backlog']),rows]


def sweep(logical):
    cases = {}
    totals = Counter()
    for params in product((22,26,30),range(len(PATTERNS)),('1','101','1001'),
                          (12,32,48,64,80),(0,1)):
        edge,i,mask,latency,stage = params
        delays = LogicalDelays(PATTERNS[i]) if logical else PATTERNS[i]
        base,peak,rows = compare_case(edge,delays,mask,latency,stage)
        cases['/'.join(map(str,params))] = [base,peak,rows]
        totals['base'] += base
        for depth in (1,2,3):
            totals[f'overflow {depth}'] += peak>depth
            s,r,q = rows[3*(depth-1):3*depth]
            for name,row in zip(POLICIES,(s,r,q)):
                totals[f'{name} {depth}'] += row[0]
            for label,row in [('recycle',r),('resize',q)]:
                result = 'faster' if row[0]<s[0] else 'slower' if row[0]>s[0] else 'tie'
                totals[f'{label} {depth} {result}'] += 1
    require(len(cases)==450,'incomplete sweep')
    print('Logical' if logical else 'Physical',dict(totals),flush=True)
    return dict(totals=dict(totals),witness=cases['30/4/101/80/1'],
                held=cases['30/4/101/64/0'],original=cases['26/0/1/64/0'])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    data = [sweep(mode) for mode in (False,True)]
    script = 'const spillCredits = '+json.dumps(data,indent=2)+';\n'
    path = ROOT/'examples'/'spill_credits-data.js'
    if parser.parse_args().write:
        path.write_text(script)
    require(path.read_text()==script,'changed credit results')
