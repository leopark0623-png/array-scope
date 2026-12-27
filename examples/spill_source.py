"""Compare drain and overlap at the same storage budget after a clipped store."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.payload import experiment
from verify.diagnose import diagnose, require
from verify.handoff import make_plan
from verify.posted import JobDelays
from verify.recovery_history import history
from verify.spill_source import check
from verify.split_k import expected, compare, run

PROBE = ROOT/'build/spill-source'
DATA = ROOT/'examples/spill_source-data.js'
MODES = ('overlap','drain')
DELAYS = (1,4,8,12,20,32)


def inputs(old,new,mode,equal=False):
    args,opts = experiment([(1,3,3,1),(2,3,2,1)],(17,),tags=(2,4,1))
    opts['replace'] = (mode,*opts['replace'][1:])
    opts['posted'] = ('guarded',3,JobDelays(((old,1),(new,3))),'101000')
    if equal:
        # The cancelled tail now produces the same 9 as the new word 2.
        args[0][0][0] = -1
        args[1][0][2] = -9
    return (*args[:3],28),opts


def observed(args,opts):
    job = run(*args,**opts,binary=PROBE,observe='data')
    normal = run(*args,**opts,observe='data')
    require({k:v for k,v in job.items() if k!='sources'}==normal, 'intrusive probe')
    compare(job,expected(*args,**opts))
    history(job)
    diagnose(job,opts['posted'][1],'both',make_plan(args,opts),require_data=True)
    paths = check(job,[args[2],*opts['replace'][3]])
    return job,paths


def measure(old,new,mode):
    job,paths = observed(*inputs(old,new,mode))
    events = job['events']
    require(job['peak_scratch']==28 and job['staging']==16 and job['stale']==2 and
            job['c']==[90,-37,6,-23] and events[16][:5]==['W',0,2,4,1] and
            events[17][0]=='X' and len(job['sources'])==8, 'workload changed')
    install = next(t for t,e in enumerate(events) if e[:2]==['I',1])
    return [job['cycles'],job['waits'],install,''.join(p[1] for p in paths)]


def mutant(folder):
    """Drop just word 2 of the first new tail store, preserving word 3."""
    src = Path(folder)/'src'
    shutil.copytree(ROOT/'src',src)
    h = src/'posted.hpp'
    code = h.read_text()
    site = 'memory.at(it->pos+lane)=Word{it->data[lane],it->id,lane};'
    require(code.count(site)==1,'review mutation site')
    h.write_text(code.replace(site,'if (!(it->id==3 && lane==0)) '+site))
    binary = src/'fault'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O2',
                    '-DARRAYSCOPE_RESIDUE22','-DARRAYSCOPE_SPILL_SOURCE',
                    str(src/'split_k.cpp'),'-o',str(binary)],check=True)
    return binary


def fault(binary,equal):
    args,opts = inputs(6,4,'overlap',equal)
    clean,_ = observed(args,opts)
    bad = run(*args,**opts,binary=binary,observe='data')
    require(clean['sources'][2:4]==[[49,2,3,0],[49,3,3,1]] and
            bad['sources'][2:4]==[[49,2,1,0],[49,3,3,1]], 'wrong mutation')
    require(bad['c']==[90,-37,6 if equal else 45,-23], 'wrong fault effect')
    if equal:
        require(all(bad[k]==clean[k] for k in clean if k!='sources'), 'visible numeric change')
        history(bad)
    try:
        check(bad,[1,1])
    except ValueError as exc:
        require(str(exc)=='edge 49 word 2 expected store 3 lane 0, got [1, 0]', 'wrong alarm')
        return str(exc),bad['c']
    raise ValueError('missed stale source')


def generate():
    data = {}
    paths = Counter()
    deltas = []
    for new in DELAYS:
        rows = []
        for old in range(4,65):
            left,right = [measure(old,new,mode) for mode in MODES]
            deltas.append(right[0]-left[0])
            paths.update(left[3]+right[3])
            rows.append([left,right])
        data[new] = rows
    print('overlap wins/ties/losses',sum(d>0 for d in deltas),deltas.count(0),sum(d<0 for d in deltas),
          'drain minus overlap',min(deltas),max(deltas),'reload pairs',dict(paths))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--case',nargs=2,type=int,metavar=('OLD','NEW'))
    opts = parser.parse_args()
    if opts.case:
        old,new = opts.case
        if opts.write or not 4<=old<=64 or new not in DELAYS:
            parser.error('select OLD in 4..64 and NEW in 1,4,8,12,20,32')
        for mode in MODES:
            job,paths = observed(*inputs(old,new,mode))
            print(mode,job['cycles'],'clocks')
            print('reloads',paths,'sources',job['sources'])
            print('responses',job['returns'])
        return
    with TemporaryDirectory() as folder:
        binary = mutant(folder)
        for equal in (False,True):
            print('equal',equal,fault(binary,equal))
    js = 'const spillSourceData = '+json.dumps(generate(),separators=(',',':'))+';\n'
    if opts.write:
        DATA.write_text(js)
    require(DATA.read_text()==js,'stale source sweep')


if __name__=='__main__':
    main()
