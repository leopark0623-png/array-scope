"""Substitute each previously transferred reply at every later transfer."""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.series_study import INPUT, flags
from verify import wire, stores, recycle, residency
from verify.edges import require


def build_fault(folder):
    marker = '        const bool old=receive_wire(reply,ready,now);'
    source = (ROOT/'src/stream.hpp').read_text()
    require(source.count(marker)==1,'wire boundary changed')
    injection = """
        static Reply saved{};
        if (now==std::atoi(std::getenv("SAVE_EDGE"))) saved=reply;
        if (now==std::atoi(std::getenv("REPLAY_EDGE"))) reply=saved;
"""
    (folder/'stream.hpp').write_text('#include <cstdlib>\n'+source.replace(marker,injection+marker))
    (folder/'main.cpp').write_bytes((ROOT/'src/main.cpp').read_bytes())
    exe = folder/'substitution'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                    '-I',str(ROOT/'src'),str(folder/'main.cpp'),'-o',str(exe)],check=True,timeout=120)
    return exe


def simulate(exe,save=-1,target=-1):
    return subprocess.run([exe,*flags(2,9),'--wire','1'],input=INPUT,text=True,timeout=10,
                          capture_output=True,env=dict(os.environ,SAVE_EDGE=str(save),
                                                       REPLAY_EDGE=str(target)))


def experiment(binary):
    jobs = stores.jobs_from(INPUT,3)
    ref = json.loads(simulate(binary).stdout)
    recycle.check(ref)
    require(not residency.check(ref,jobs)['mismatches'],'reference PE')
    stores.audit(ref,jobs)
    require(ref['c']==[[-32512,-510]],'reference matrix')
    transfers = [e for e in ref['wire'] if e[1] in ('drop','take')]
    require([e[0] for e in transfers]==[14,15,16,17,21,22,71,72],'unexpected transfers')
    cases = []
    with tempfile.TemporaryDirectory() as tmp:
        exe = build_fault(Path(tmp))
        require(json.loads(simulate(exe).stdout)==ref,'instrumentation changed baseline')
        for j,dst in enumerate(transfers):
            t = dst[0]
            for src in transfers[:j]:
                proc = simulate(exe,src[0],t)
                row = dict(saved=src[0],target=t,verdict='rejected',store=None,c0=None,c1=None)
                cases.append(row)
                if src[2:4]!=dst[2:4]:
                    require(proc.returncode==1 and not proc.stdout and
                            'reply to free slot' in proc.stderr,proc.stderr or 'wrong slot accepted')
                    continue
                require(proc.returncode==0,proc.stderr)
                bad = json.loads(proc.stdout)
                try:
                    wire.check(bad)
                except ValueError as err:
                    require(f'wire mismatch at clock {t}:' in str(err),str(err))
                else:
                    raise AssertionError('substitution escaped comparison')
                # Each active transfer feeds one of four scalar products in order.
                terms = [e[4][0][1]*e[4][1][1] for e in transfers if e[1]=='take']
                terms[j-2] = src[4][0][1]*src[4][1][1]
                expected = [sum(terms[:2]),sum(terms[2:])]
                require(bad['c']==[expected],'unexpected replay result')
                first = next(a['cycle'] for a,b in zip(ref['inspection'],bad['inspection']) if a!=b)
                require(first==t,'unexpected first PE difference')
                if src[0]==16 and t==17:
                    require(bad['trace']==ref['trace'] and bad['c']==ref['c'],'masked replay')
                    audit = stores.audit(bad,jobs)
                    require(not any(audit[k] for k in ('first_store','visible_errors','snapshot_drift')),
                            'output audit of equal products')
                    row.update(verdict='masked',c0=expected[0],c1=expected[1])
                    continue
                require(bad['c']!=ref['c'],'unanticipated alias')
                require(bad['transaction']['commit_cycle']==24,'commit shifted')
                edge = next(i for i,(a,b) in enumerate(zip(ref['trace'],bad['trace'])) if a!=b)
                require(edge==(18 if t<20 else 23),'unexpected first trace error')
                try:
                    stores.audit(bad,jobs)
                except ValueError as err:
                    require(str(err)==f'wrong bus data at {edge}',str(err))
                else:
                    raise AssertionError('bad result escaped store audit')
                row.update(verdict='corrupted',store=edge,c0=expected[0],c1=expected[1])
    return dict(transfers=transfers,cases=cases,correct=ref['c'][0])


def outputs(binary):
    data = experiment(binary)
    out = io.StringIO()
    table = csv.DictWriter(out,fieldnames=list(data['cases'][0]),lineterminator='\n')
    table.writeheader()
    table.writerows(data['cases'])
    yield 'wire.csv',out.getvalue()
    yield '../wire.html',(HERE/'wire.template').read_text().replace(
        'WIRE_DATA',json.dumps(data,separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    for name,text in outputs(ROOT/'build/arrayscope'):
        path = HERE/name
        if args.check:
            require(path.read_bytes()==text.encode(),f'{name} differs')
            print('Verified',name)
        else:
            path.write_bytes(text.encode())
