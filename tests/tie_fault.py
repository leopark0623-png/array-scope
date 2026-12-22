"""Remove the age increment for a younger winner in a disposable C++ build."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.range_study import CASES
from examples.launch_study import capture, stimulus
from verify.edges import require
from verify.prediction import decisions


def experiment():
    args = CASES[444][0]
    good = capture(ROOT/'build/arrayscope',*args,predict=(1,0),sample='range')[2]
    raw,flags = stimulus(*args)
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        for p in (ROOT/'src').glob('*.hpp'):
            source = p.read_text()
            if p.name=='flight_range.hpp':
                require(source.count('int(prior>i)')==1,'tie comparison changed')
                source = source.replace('int(prior>i)','0')
            (out/p.name).write_text(source)
        (out/'main.cpp').write_bytes((ROOT/'src/main.cpp').read_bytes())
        compiler = shlex.split(os.environ.get('CXX','c++'))
        subprocess.run([*compiler,'-std=c++17','-O1',str(out/'main.cpp'),'-o',str(out/'fault')],
                       check=True,timeout=120)
        bad = json.loads(subprocess.check_output([out/'fault',*flags,'--predict-from','1',
                                                  '--sample-at','range'],text=True,input=raw,timeout=15))
    require(good['c']==bad['c'],'different arithmetic')
    for key,t in [('training',22),('issue_audit',23)]:
        pair = next(((a,b) for a,b in zip(good[key],bad[key]) if a!=b),None)
        require(pair and pair[0][0]==pair[1][0]==t,'unexpected divergence')
        print(key,*pair)
    cycles = [r['stats']['cycles'] for r in (good,bad)]
    require(cycles==[87,116],'changed penalty')
    try:
        list(decisions(bad))
    except ValueError as error:
        require(str(error)=='wrong training sample','unexpected failure')
        print('Identical output',good['c'],'at',*cycles,'clocks. Rejected',error)
        return
    raise ValueError('bad sample escaped the observer')


if __name__=='__main__':
    experiment()
