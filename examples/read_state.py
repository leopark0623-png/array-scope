"""Reproduce cancellation at a response edge and inspect overlapping lifetimes."""
import argparse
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
from verify.diagnose import require
from verify.posted import JobDelays
from verify.publication import publication
from verify.reload_wait import interrupted
from verify.spill_source import check
from verify.split_k import compare, expected, run

PROBE = ROOT/'build/read-state'
DATA = ROOT/'examples/read_state-data.js'
# Reset edges, per-job read delays, shared return mask, descriptor burst limit.
CASES = {
    'collision': ((21,),(7,3),'1',1),
    'later': ((22,),(7,3),'1',1),
    'reserved': ((15,),(4,3),'1',1),
    'priority': ((15,),(4,3),'1',None),
    'busy': ((15,),(18,3),'1',1),
    'nested': ((15,31),(64,30,5),'1',1),
    'minimal': ((15,),(1,3),'1',1),
}


def inputs(edges,reads,mask='1',burst=1):
    require(len(reads)==len(edges)+1,'missing delay')
    args,opts = experiment([(1,2,1,1)]*len(reads),edges,tags=(2,4,1))
    for i,(a,b) in enumerate(opts['replace'][2],1):
        a[0][0] = i
    opts['posted'] = ('address',3,JobDelays(tuple((1,d) for d in reads)),mask)
    opts['reply_burst'] = burst
    return (*args[:3],26),opts


def audit(args,opts):
    j = run(*args,**opts,binary=PROBE)
    normal = run(*args,**opts)
    require(normal=={k:v for k,v in j.items() if k not in ('read_state','sources')},
            'instrumentation changed the result')
    compare(j,expected(*args,**opts))
    _,ready,rest,depths = opts['replace']
    publication(j,[args[:2],*rest],opts['reset'],ready)
    check(j,[args[2],*depths])
    return j,interrupted(j,*opts['posted'][2:],opts['reply_burst'])


def mutant(folder):
    """Remove the response owner check only in a disposable test build."""
    src = Path(folder)/'src'
    shutil.copytree(ROOT/'src',src)
    header = src/'posted.hpp'
    text = header.read_text()
    site = '} else if (!it->stale) {\n            waiting_read=false;'
    require(text.count(site)==1,'review response mutation')
    header.write_text(text.replace(site,'} else {\n            waiting_read=false;'))
    binary = src/'fault'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O1',
                    '-DARRAYSCOPE_RESIDUE22','-DARRAYSCOPE_SPILL_SOURCE',
                    '-DARRAYSCOPE_READ_STATE',str(src/'split_k.cpp'),'-o',str(binary)],check=True)
    return binary


def inject(binary,args,opts,clean,changes=None):
    bad = run(*args,**opts,binary=binary)
    require({k:v for k,v in bad.items() if k!='read_state'}==
            {k:v for k,v in clean.items() if k!='read_state'},'externally visible fault')
    if changes is not None:
        for t,(left,right) in enumerate(zip(clean['read_state'],bad['read_state'],strict=True)):
            pair = [left[1:],right[1:]]
            if not changes or changes[-1][1:]!=pair:
                changes.append([t,*pair])
    first = next((r[0]+1 for r in clean['returns'] if r[2]=='R' and r[4]),None)
    try:
        interrupted(bad,*opts['posted'][2:],opts['reply_burst'])
    except ValueError as error:
        require(first is not None and str(error)==f'read register mismatch at edge {first}',
                'unexpected alarm')
        return [first,clean['read_state'][first][1:],bad['read_state'][first][1:]]
    require(first is None and clean==bad,'missed fault')
    return None


def sweep(binary):
    # Address 0 is reloaded at edge 14. Exercise both sides of every due edge.
    for delay in range(1,65):
        for offset in (0,1):
            edge = 14+delay+offset
            args,opts = inputs((edge,),(delay,3))
            j,result = audit(args,opts)
            require(result['reads'][0]==[1,14,14+delay+int(offset==0),0,int(offset==0)],
                    'unexpected first read')
            found = inject(binary,args,opts,j)
            require(bool(found)==(offset==0),'bad boundary detection')
    print('64 silent corruptions detected and 64 late-reset controls passed')


def replay(name,binary):
    args,opts = inputs(*CASES[name])
    j,result = audit(args,opts)
    changes = []
    alarm = inject(binary,args,opts,j,changes)
    return dict(**result,events=''.join(e[0] for e in j['events']),output=j['c'],changes=changes,
                resets=list(opts['reset']),alarm=alarm)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--case',choices=CASES)
    group.add_argument('--write',action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        binary = mutant(folder)
        if args.case:
            print(json.dumps(replay(args.case,binary),indent=2))
            return
        sweep(binary)
        cases = {name:replay(name,binary) for name in CASES}
    js = 'const readStateCases = '+json.dumps(cases,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js)
    require(DATA.read_text()==js,'stale read state data')


if __name__=='__main__':
    main()
