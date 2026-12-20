"""Rebuild a wait-sensitive cache failure and its locally minimal witness."""
import json
import subprocess
from dataclasses import replace
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cache_study import build_mutant
from verify.shrink import Case, execute, reduce_case


def seed():
    a = ((-7,4,6,11),(9,-3,12,1),(2,7,-8,19),(5,-1,-4,3))
    b = ((3,0,-1,5),(2,5,7,-2),(4,-9,-2,6),(3,11,5,8))
    path = (0,4,5,1,2,3,7,6,10,11,9,8,12,13,14,15)
    r,w = Case(a,b,path,(),()).counts()
    return Case(a,b,path,(2,)*r,(2,)*w)


def outputs(binary):
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        mutant = build_mutant(Path(tmp),gated=True)
        original = seed()
        small,steps = reduce_case(original,lambda case: execute(mutant,case))
        for case in (original,small):
            clean = execute(binary,case)
            if clean['first'] is not None or not clean['output_matches']:
                raise ValueError('unexpected baseline error')
        if (small.shape!=(2,1,2) or small.reads!=(0,0,1,0,0) or any(small.writes)
                or steps[-1]['first']['fields']!=['east'] or not steps[-1]['output_matches']):
            raise ValueError('unexpected witness')
        sweep = []
        for delay in range(-1,21):
            trial = replace(small,reads=tuple(int(delay==i) for i in range(5)),
                            writes=tuple(int(delay==i+5) for i in range(16)))
            control,fault = [execute(exe,trial) for exe in (binary,mutant)]
            if (control['first'] or bool(fault['first'])!=(delay==2)
                    or not control['output_matches'] or not fault['output_matches']):
                raise ValueError('incorrect delay sensitivity')
            if delay==2 and fault!=steps[-1]:
                raise ValueError('reduced witness changed')
            # Record actual port and register events for the timeline.
            run = json.loads(subprocess.check_output([mutant,*trial.args()],input=trial.stdin(),
                                                     text=True,timeout=10))
            trace = run['trace']
            beat = [e for e in trace if e['target']==1 and e['panel']=='A']
            uses = [f for f in run['inspection'] if f['origin'] in ([1,0],[1,1])]
            if (not beat[-1]['ready'] or beat[-1]['data']!='09' or len(uses)!=2
                    or uses[0]['cells'][0][1]!=9 or not uses[1]['hits'][0]
                    or uses[1]['cells'][0][1]!=(-7 if delay==2 else 9)):
                raise ValueError('inconsistent replay')
            sweep.append(dict(offer=beat[0]['cycle'],accept=beat[-1]['cycle'],
                              use=uses[0]['cycle'],reuse=uses[1]['cycle'],
                              value=uses[1]['cells'][0][1],cycles=len(trace),
                              blocked=[e['cycle'] for e in trace if e['valid'] and not e['ready']]))
        yield 'reduced.txt',small.stdin()
        result = dict(args=small.args(),before=steps[0],after=steps[-1],changes=len(steps)-1,
                      sweep=sweep)
        yield 'reduction.js','const study = '+json.dumps(result,separators=(',',':'))+';\n'


if __name__=='__main__':
    for name,text in outputs(ROOT/'build'/'arrayscope'):
        print(name)
        print(text)
