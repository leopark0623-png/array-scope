"""Replay every feasible constant depth and build the offline port comparison."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.split_k import matrices, MASKS
from verify.split_k import run, expected, compare

MODES = ('serial', 'shared', 'a-first', 'dual', 'ping')
FAULT = ([[2,3]], [[5],[7]], 1, 6, ('1','1','1000'))


def witness():
    """Change the release clock only in a temporary copy."""
    correct = run(*FAULT,refill='dual')
    baseline = expected(*FAULT,refill='dual')
    compare(correct,baseline)
    source = (ROOT/'src/split_k.cpp').read_text()
    for old,new in [('int a=0, b=0, t=0;', 'int a=0, b=0, t=0, start=clk.cycle;'),
                    ('last<t ', 'last<clk.cycle-start '),
                    ('last>=t ', 'last>=clk.cycle-start ')]:
        if source.count(old)!=1:
            raise ValueError('mutation site changed')
        source = source.replace(old,new)
    with TemporaryDirectory() as folder:
        path = Path(folder)/'elapsed.cpp'
        path.write_text(source)
        binary = path.with_suffix('')
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')), '-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22','-I',ROOT/'src',path,'-o',binary], check=True)
        wrong = run(*FAULT,refill='dual',binary=binary)
    try:
        compare(wrong,baseline)
    except ValueError as e:
        if not str(e).startswith('clock 3 '):
            raise
    else:
        raise ValueError('undetected early write')
    if correct['c']!=[31] or wrong['c']!=[35]:
        raise ValueError('unexpected arithmetic')
    return [correct,wrong]


def study():
    a,b = matrices()
    data = dict(witness=witness(),cases={},clocks=0)
    for service,masks in MASKS.items():
        rows = data['cases'][service] = {}
        for name in MODES:
            mode = None if name=='serial' else name
            points = rows[name] = []
            for d in range(1,65 if name=='ping' else 129):
                args = a,b,d,2048,masks
                job = run(*args,refill=mode)
                compare(job,expected(*args,refill=mode))
                data['clocks'] += job['cycles']
                events = [e for e in job['events'] if e[0]=='P']
                both = sum(e[6] and e[-1]=='take' for e in events)
                live = sum(e[-1]=='live' for e in events)
                port = sum(e[-1]=='port' for e in events)
                spill = job['bytes']['W']+job['bytes']['R']
                # The tile dimensions make every transfer exactly eight bytes.
                work = 1184+46*((383//d)+1)+spill//8
                if job['cycles']!=work+job['waits']-both or job['scratch']>2048:
                    raise ValueError((service,name,d))
                points.append([job['cycles'],both,live,port,spill,job['waits'],job['kept']])
            best = min(x[0] for x in points)
            print(service,name,'best',best,[j for j,x in enumerate(points,1) if x[0]==best],
                  'D64',points[63],flush=True)
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    options=parser.parse_args()
    data=study()
    print(data['clocks'],'clocks checked')
    output='const refillData = '+json.dumps(data,separators=(',',':'))+';\n'
    file=Path(__file__).with_suffix('.js')
    if options.check:
        if file.read_text()!=output:
            raise ValueError('stale refill data')
    else:
        with file.open('x') as f:
            f.write(output)
