"""Reproduce a silent stale product in an isolated build with one missing guard."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify import late
from verify.edges import require


def experiment():
    case = 1,1,'1',[(-1,5,[[2]],[[3]]),(1,4,[[-1]],[[7]]),(2,4,[[5]],[[7]])]
    baseline = late.simulate(case)
    require(baseline['c']==[[35]] and baseline['finish']==9,'unexpected baseline')
    source = (ROOT/'src/late.cpp').read_text()
    guard = 'if (guard) ++waits;'
    require(source.count(guard)==1,'guard changed')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'fault.cpp'
        path.write_text(source.replace(guard,'if (false) ++waits;'))
        exe = Path(tmp)/'fault'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                        '-I',str(ROOT/'src'),str(path),'-o',str(exe)],check=True)
        run = json.loads(subprocess.check_output([exe],input=late.encode(*case),
                                                 text=True,timeout=10))
    require(run['c']==[[6]] and run['finish']==5 and run['peak']==2 and
            run['trace'][5]['offer']==0 and run['trace'][5]['action']=='take',
            'stale product was not reproduced')
    try:
        late.check(run,case)
    except ValueError as e:
        require('clock 3' in str(e),'missed first bad issue')
        print('First divergence at 3. Unsafe result 6 at 5. Guarded result 35 at 9.')
        return
    raise AssertionError('stale result escaped detection')


if __name__=='__main__':
    experiment()
