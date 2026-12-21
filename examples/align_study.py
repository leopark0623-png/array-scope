"""Replay one shared policy over every independent start of the three ports."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import alignment
import blind
from blind_study import JOBS, OPTS, CAPACITY, CUT, COST
from partition_study import replay


def experiment(binary, commit):
    opts = OPTS[:8]+(commit,)
    args = JOBS,opts,CAPACITY,CUT,COST
    _,period,orbits,tables = alignment.tables(*args)
    common = blind.choose(*args,max_wait=period-1)
    fixed = alignment.choose(*args,fixed=True,max_wait=period-1)
    joint = alignment.choose(*args,max_wait=period-1)
    cases = []
    for group,orbit in enumerate(orbits):
        for offsets in orbit:
            cases.append(dict(key=offsets,group=group))
    policies = []
    for label,policy in [('Common shift',common),('Fixed layout',fixed),('Joint search',joint)]:
        plans = alignment.expand(orbits,tables,policy.splits,COST,policy.wait)
        results = []
        for case in cases:
            key = case['key']
            plan = plans[key]
            run = replay(binary,JOBS,alignment.shift(opts,key),CAPACITY,CUT,COST,plan,policy.wait)
            log = run['trace']
            first = next(e['cycle'] for e in log if e['visible']==0)
            offer = next(e['cycle'] for e in log if e['generation']==2 and e['panel']=='K')
            results.append([first,plan.reset,offer,plan.cycles])
        if max(v[3] for v,c in zip(results,cases) if policy is not common or c['group']==0)!=policy.worst:
            raise ValueError('unexpected replay bound')
        policies.append(dict(name=label,wait=policy.wait,splits=policy.splits,
                             bound=policy.worst,runs=results))
    return dict(commit=commit,period=period,cases=cases,policies=policies)


def outputs(binary):
    data = [experiment(binary,m) for m in ('1','001','00001')]
    yield 'alignment.js','const alignments = '+json.dumps(data,separators=(',',':'))+';\n'


if __name__=='__main__':
    for mask in ('1','001','00001'):
        study = experiment(ROOT/'build/arrayscope',mask)
        for p in study['policies']:
            worst = max(v[3] for v in p['runs'])
            keys = [c['key'] for c,v in zip(study['cases'],p['runs']) if v[3]==worst]
            print(mask,p['name'],p['splits'],'wait',p['wait'],'bound',p['bound'],
                  'observed',worst,'at',keys)
