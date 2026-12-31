"""Generate the offline two-switch dataset from the C++ schedule compiler."""
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.sample_time import table, stationary

PHASE = 2017
EXTRA = ((8,16), (16,32), (4,12), (10,20), (11,18), (12,36), (18,54))


def source(c):
    return ''.join(f'{a[1]} {a[3]} {b[1]}\n' for a,b in zip(*c,strict=True))


def compile_table(c):
    lines = subprocess.check_output([ROOT/'build/late-feedback'],text=True,input=source(c))
    cases, policy, fixed = {}, {}, None
    for line in lines.splitlines():
        kind,*fields = line.split()
        a,b,*data = map(int,fields)
        if kind=='case':
            cases[a,b] = data
        elif kind=='row':
            policy[a,b] = data
        elif kind=='fixed':
            fixed = [a,b,*data]
        else:
            raise ValueError(kind)
    if list(cases)!=list(combinations(range(19,64),2)) or fixed is None:
        raise ValueError('missing futures or fixed plan')
    return cases,policy,fixed


def dataset(c,compiled):
    cases,policy,fixed = compiled
    return dict(cases=[[a,b,*v] for (a,b),v in cases.items()],
                policy={f'{a},{b}':v for (a,b),v in policy.items()},fixed=fixed,
                phase=PHASE, cold=c[0][PHASE][3], warm=[[r[1] for r in cal] for cal in c])


def payload(c,compiled):
    return json.dumps(dataset(c,compiled),separators=(',',':'))


if __name__=='__main__':
    c = table(),stationary()
    compiled = compile_table(c)
    if sys.argv[1:]==['--emit']:
        print(payload(c,compiled))
    elif not sys.argv[1:]:
        cases,policy,fixed = compiled
        print(len(cases),'futures, fixed peak and plan',fixed)
        for d,e in ((True,True),(False,True),(True,False),(False,False)):
            rows = [v for (a,b),v in policy.items() if (a>=0,b>=0)==(d,e)]
            print('duration',d,'elapsed',e,'entries',len(rows),'peak',max(v[0] for v in rows))
    else:
        sys.exit('usage: late_feedback.py [--emit]')
