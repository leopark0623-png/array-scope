"""Remove one elastic refill in a temporary copy of the real bank controller."""
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
from random import Random
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'tests')]
from examples.cadence import EXE
from examples.mutations import replace_once
from test_model import encode, matmul, operands
from verify.edges import require
from verify.bank_watch import Policy, audit, schedule

SMALL = ([[1,1]],[[2],[3]])


def run(job,p,exe=EXE,miss=-1,watch=4,*,link=None,reverse_tie=False):
    args = [exe,*'--resume 1 --trace 1 --order snake --cache 2 --sum-guard 13'.split(),
            '--check-advance',str(watch),'--banks',str(p.banks),'--size',str(p.size),
            '--skew-a',str(p.a),'--skew-b',str(p.b),'--copy-width',str(p.width),
            '--bandwidth',str(p.width),'--stalls',str(int(p.stalls)),
            '--read-ready',p.read,'--write-ready',p.write]
    if p.mode:
        args += ['--response',p.mode,'--response-ready',p.mask]
    if link:
        args += ['--return-path',link.policy,'--latency',','.join(map(str,link.latency))]
    if p.reset>=0:
        args += ['--reset-at',str(p.reset)]
    result = json.loads(subprocess.check_output(args,input=encode(*job),text=True,timeout=10,
                                               env=dict(os.environ,MISS=str(miss))))
    require(result['c']==matmul(*job),'wrong matrix')
    if watch:
        audit(result,job,p,miss,link=link,reverse_tie=reverse_tie)
    return result


@contextmanager
def faulty():
    src = ROOT/'src'
    body = replace_once((src/'stream.hpp').read_text(),
        '(!valid || cfg.response=="elastic")) {',
        '(!valid || (cfg.response=="elastic" && s.cycles!=std::atoi(std::getenv("MISS"))))) {')
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        path = Path(tmp)
        (path/'stream.hpp').write_text('#include <cstdlib>\n'+body)
        (path/'main.cpp').write_bytes((src/'main.cpp').read_bytes())
        exe = path/'bank'
        flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),*flags,
                        '-DARRAYSCOPE_FLIGHT','-I',src,path/'main.cpp','-o',exe],
                       check=True,timeout=120)
        yield exe


def capture(run):
    enabled = {s[0]:s[3] for s in run['flight']['samples']}
    for e in run['trace']:
        reply = e.get('response',{})
        grants = [g[:2] for g in e.get('grants',[])]
        bus = e['panel'] if e['ready'] else '-'
        yield [grants,reply.get('issued',-1),int(reply.get('ready',False)),
               enabled.get(e['cycle'],-1),bus]


def sweep():
    counts = Counter()
    records = []
    # Store repeated clock states only once across all captures.
    catalog = {}

    def pack(result):
        return [catalog.setdefault(json.dumps(row,separators=(',',':')),len(catalog))
                for row in capture(result)]

    with faulty() as exe:
        for job in (SMALL,operands(4,5,4,Random(216)),operands(5,3,6,Random(17))):
            for mask in ('1','01','001','101'):
                for skew in ((0,0),(1,2)) if job!=SMALL else [(0,0)]:
                    p = (Policy(size=2,banks=2,width=2,mask=mask) if job==SMALL else
                         Policy(a=skew[0],b=skew[1],mask=mask,stalls=True))
                    clean = run(job,p)
                    require(clean==run(job,p,exe),'control drift')
                    counts['controls'] += 1
                    record = dict(shape=[len(job[0]),len(job[1]),len(job[1][0])],
                                  size=p.size,skew=skew,mask=mask,clean=pack(clean),faults=[])
                    records.append(record)
                    for t,(_,grants,reply,_) in enumerate(schedule(job,p)):
                        if not grants or not reply or not reply['ready']:
                            continue
                        changed = run(job,p,exe,t)
                        same = clean['flight']['samples']==changed['flight']['samples']
                        diff = len(changed['trace'])-len(clean['trace'])
                        counts['faults'] += 1
                        counts['identical_samples'] += int(same)
                        counts['same_runtime'] += int(diff==0)
                        record['faults'].append([t,same,pack(changed)])
                        if job==SMALL:
                            print(mask,t,len(clean['trace']),len(changed['trace']),same)
    print(dict(counts))
    require(counts==dict(controls=20,faults=220,identical_samples=137,same_runtime=137),
            'coverage changed')
    return 'const data='+json.dumps(dict(rows=list(map(json.loads,catalog)),runs=records),
                                    separators=(',',':'))+';'



if __name__=='__main__':
    require((ROOT/'bank-watch.html').read_text().count(sweep())==1,'stale traces')
