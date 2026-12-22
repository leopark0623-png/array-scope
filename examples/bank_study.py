"""Locate an abandoned partial word in the replacement bank."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mutations import replace_once
from verify.stores import audit, jobs_from, need


def inject(folder):
    for name in ('main.cpp', *sorted(p.name for p in (ROOT/'src').glob('*.hpp'))):
        src = (ROOT/'src'/name).read_text()
        if name=='sink.hpp':
            src = replace_once(src,'    Bank published, pending;', '''    Bank published, pending;
    int recent = -1, poison = -1, stale = 0;''')
            src = replace_once(src,'        pending = Bank{};', '''        if (count%4) {
            poison = recent;
            stale = pending.data.at(recent);
        }
        pending = Bank{};''')
            src = replace_once(src,'            pending.data[index] = std::uint8_t(x);',
                               '''            recent = index;
            pending.data[index] = std::uint8_t(index==poison ? stale : x);''')
        (folder/name).write_text(src)
    exe = folder/'fault'
    compiler = shlex.split(os.environ.get('CXX','c++'))
    flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
    subprocess.run([*compiler,*flags,str(folder/'main.cpp'),'-o',str(exe)],check=True,timeout=120)
    return exe


def capture(exe,data,width,reset):
    args = ['--resume','1','--trace','1','--replace','1','--audit-output','1',
            '--size','2','--bandwidth',str(width),'--reset-at',str(reset),
            '--write-ready','01','--commit-ready','00001']
    return json.loads(subprocess.check_output([exe,*args],input=data,text=True,timeout=10))


def study(binary,fault):
    data = (ROOT/'examples/bank.txt').read_text()
    jobs = jobs_from(data)
    rows = []
    for width in range(1,9):
        normal = capture(binary,data,width,999)
        for t in range(len(normal['trace'])+1):
            clean = capture(binary,data,width,t)
            bad = capture(fault,data,width,t)
            need(clean['trace']==bad['trace'],'external traces differ')
            ref,obs = audit(clean,jobs),audit(bad,jobs)
            need(not ref['first_store'] and not ref['visible_errors']
                 and not ref['snapshot_drift'] and not obs['snapshot_drift'],'unexpected drift')
            n = clean['transaction']['discarded_bytes']
            # Single old tile. Its last accepted byte has linear address n-1.
            partial = bool(n%4)
            before = clean['stores'][n-1] if partial else None
            expected = bytearray.fromhex(ref['expected'])
            if partial:
                expected[n-1] = before[2]
            changed = expected.hex()!=ref['expected']
            need(obs['published']==expected.hex() and bool(obs['first_store'])==changed
                 and obs['visible_errors']==([n-1] if changed else []),'unexpected corruption')
            if changed:
                first = obs['first_store']
                need(first['address']==n-1 and first['previous']==(before[0],before[2])
                     and first['generation']==1,'wrong store location')
            event = normal['trace'][t] if t<len(normal['trace']) else None
            rows.append(dict(width=width,reset=t,discarded=n,
                             phase=event['phase'] if event else 'finished',
                             ready=event['ready'] if event else False,
                             previous=before,first=obs['first_store'],commit=obs['committed_at'],
                             expected=ref['expected'],published=obs['published']))
    return rows


def outputs(binary):
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        rows = study(binary,inject(Path(tmp)))
        yield 'bank.js','const bank = '+json.dumps(rows,separators=(',',':'))+';\n'


if __name__=='__main__':
    for name,body in outputs(ROOT/'build'/'arrayscope'):
        print(body,end='')
