"""Compare arithmetic and independent timing monitors on the same faulty run."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import random
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'tests')]
from examples.mutations import replace_once
from test_model import encode, matmul, operands
from verify.cadence import audit, calendar
from verify.edges import require

EXE = ROOT/'build/flight'
SHAPES = [(1,3,1),(1,4,1),(3,5,2),(4,8,4)]


@contextmanager
def mutant():
    # Only change the joint enable. The mesh and arithmetic reference still
    # agree with each other. The monitor lives in a different header.
    src = ROOT/'src'
    body = replace_once((src/'stream.hpp').read_text(),'cfg.stalls && step%5 == 2',
                        'cfg.stalls && step%5 == shift')
    body = replace_once(body,'            mesh.clear();','''            mesh.clear();
            const int shift = std::atoi(std::getenv("HOLD_SLOT"));''')
    # If the last scheduled bubble precedes the final MAC, move it
    # to the retirement boundary. Late and omitted remain distinct.
    body = replace_once(body,'            mesh.retire(t,sums,p.k);','''            if (shift==3 && (p.k+t.h+t.w-2)%5==3) {
                edge();
                observe(mesh,t,id,resident,false);
                read(staged,"stall",id,p.k+t.h+t.w-2);
            }
            mesh.retire(t,sums,p.k);''')
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        path = Path(tmp)
        (path/'stream.hpp').write_text('#include <cstdlib>\n'+body)
        (path/'main.cpp').write_bytes((src/'main.cpp').read_bytes())
        flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
        exe = path/'changed'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),*flags,'-DARRAYSCOPE_FLIGHT',
                        '-I',src,path/'main.cpp','-o',exe],check=True,timeout=120)
        yield exe


def run(exe,job,policy,slot=2,guard=13,watch=True):
    width,read,write,reset,stalls = policy
    args = [exe,*'--resume 1 --trace 1 --size 4'.split(),'--bandwidth',str(width),
            '--read-ready',read,'--write-ready',write,'--stalls',str(int(stalls))]
    if guard:
        args += ['--sum-guard',str(guard)]
    if watch:
        args += ['--check-advance','1']
    if reset>=0:
        args += ['--reset-at',str(reset)]
    result = json.loads(subprocess.check_output(args,text=True,input=encode(*job),
                        env=dict(os.environ,HOLD_SLOT=str(slot)),timeout=10))
    require(result['c']==matmul(*job),'wrong output')
    return result


def experiment():
    rng = random.Random(213)
    jobs = [([[1,2,3]],[[4],[5],[6]]),([[1,2,3,4]],[[4],[5],[6],[7]])]
    jobs += [operands(*shape,rng) for shape in SHAPES[2:]]
    rows = []
    counts = [0]*4
    with mutant() as exe:
        for idx,job in enumerate(jobs):
            for width in (1,3,8):
                read,write = ('1','1') if width==8 else ('001','01')
                policy = (width,read,write,-1,True)
                start = next(i for i,e in enumerate(calendar(*job,*policy)) if e[0])
                for reset in (-1,start+1,start+2,start+3):
                    policy = (width,read,write,reset,True)
                    for guard in (13,263):
                        clean = run(EXE,job,policy,guard=guard)
                        require(not audit(clean,*job,*policy,guard)['first'],'false alarm')
                        for mode,slot in enumerate((2,1,3,5)):
                            got = run(exe,job,policy,slot,guard)
                            result = audit(got,*job,*policy,guard)
                            require(got['flight']['trigger']==-1,'unexpected arithmetic alarm')
                            if not mode:
                                require(clean==got,'mutant control drift')
                            else:
                                require(result['first'] is not None,'timing fault escaped')
                            counts[mode]+=1
                            if idx in (0,1) and width==8 and guard==13 and reset in (-1,start+2):
                                rows.append(dict(k=idx+3,reset=reset,mode=mode,
                                                 output=got['c'][0][0],**result))
    print('control, early, late slot, suppressed',counts)
    return rows


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page',type=Path)
    args = parser.parse_args()
    html = (ROOT/'cadence.html').read_text()
    data = 'const trials='+json.dumps(experiment(),separators=(',',':'))+';'
    require(html.count(data)==1,'stale timeline')
    if args.page:
        with args.page.open('x',encoding='utf8') as f:
            f.write(html)
