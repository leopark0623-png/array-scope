"""Exercise a shared read/write port across the last advance of each tile."""
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'tests')]
from examples.cache_boundary import cases, EXE
from examples.mutations import replace_once
from test_model import encode, matmul
from verify.edges import require
from verify.staging import audit, staged

JOB = ([[1,1]],[[2,3],[2,3]])
LAYOUT = (1,2,'row')
MASKS = ('1','01','10','001','010','011','100','101','110')


def run(job,layout,policy,budget,skip=False,exe=EXE,fault='none',visit=-1,watch=3):
    size,cache,order = layout
    width,read,write,reset,stalls = policy
    args = [exe,*'--resume 1 --trace 1 --sum-guard 13'.split(),
            '--check-advance',str(watch),'--size',str(size),'--cache',str(cache),
            '--bandwidth',str(width),'--read-ready',read,'--write-ready',write,
            '--stalls',str(int(stalls)),'--stage',str(budget),'--skip-final-prefetch',str(int(skip))]
    args += ['--path',','.join(map(str,order))] if isinstance(order,list) else ['--order',order]
    if reset>=0:
        args += ['--reset-at',str(reset)]
    raw = subprocess.check_output(args,input=encode(*job),text=True,timeout=10,
                                  env=dict(os.environ,STAGE_FAULT=fault,STAGE_VISIT=str(visit)))
    got = json.loads(raw)
    require(got['c']==matmul(*job),'wrong product')
    require(got['flight']['trigger']==-1,'arithmetic alarm')
    if watch==3:
        first = audit(got,job,layout,policy,budget,skip)
        require((first is None)==(fault=='none'),'unexpected timing verdict')
    return got


@contextmanager
def faulty():
    # Temporarily withdraw a held request or forget its accepted suffix.
    src = ROOT/'src'
    body = replace_once((src/'stream.hpp').read_text(),
        '            if (generation!=2 || cfg.retry_ports==1) drain(id);',
        '''            const bool selected = id==std::atoi(std::getenv("STAGE_VISIT"));
            const std::string mode = std::getenv("STAGE_FAULT");
            const Beat saved = port;
            if (selected && !saved.valid()) throw std::logic_error("no blocked read");
            if (selected && mode=="withdraw") port=Beat{};
            if (generation!=2 || cfg.retry_ports==1) drain(id);
            if (selected && mode=="repeat") {
                auto& bytes = saved.panel=='A' ? staged.a : staged.b;
                bytes.resize(saved.offset);
            }''')
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        path = Path(tmp)
        (path/'stream.hpp').write_text('#include <cstdlib>\n'+body)
        (path/'main.cpp').write_bytes((src/'main.cpp').read_bytes())
        exe = path/'staged'
        flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),*flags,
                        '-DARRAYSCOPE_FLIGHT','-I',src,path/'main.cpp','-o',exe],
                       check=True,timeout=120)
        yield exe


def crossings(plan):
    for t,row in enumerate(plan[:-1]):
        if row.early and not row.accepted and row.sample and not plan[t+1].sample:
            yield t,row.sample[1]


def inject():
    counts = Counter()
    with faulty() as exe:
        for job,layout,policy in cases():
            width = policy[0]
            for budget in (width-1,width,2*width,32):
                plan = list(staged(job,layout,policy,budget))
                clean = run(job,layout,policy,budget)
                require(clean==run(job,layout,policy,budget,exe=exe),'control drift')
                counts['controls'] += 1
                for t,visit in crossings(plan):
                    for fault in ('withdraw','repeat'):
                        got = run(job,layout,policy,budget,exe=exe,fault=fault,visit=visit)
                        first = got['advance_watch']['first']
                        # For a repeat, the schedule changes only when demand
                        # resumes after the last output byte of this visit.
                        due = t+1
                        if fault=='repeat':
                            due = 1+max(i for i,e in enumerate(plan)
                                        if e.target==visit and e.panel=='C')
                        require(first['cycle']==due,'wrong first divergence')
                        counts[fault] += 1
                        counts[first['field']] += 1
    print('Injected',dict(counts))
    return counts


def sweep():
    results = []
    for read in MASKS:
        for write in MASKS:
            policy = (1,read,write,-1,False)
            row = []
            for budget,skip in ((0,False),(1,False),(2,False),(2,True)):
                got = run(JOB,LAYOUT,policy,budget,skip)
                stats = got['stats']
                require((stats['read_bytes'],stats['write_bytes'])==(6,8),'traffic changed')
                bus = ''.join(e['panel'] if e['ready'] else e['panel'].lower() for e in got['trace'])
                wave = [s[0] for s in got['flight']['samples']]
                row.append([bus,wave,stats['drain']])
            results.append([read,write,row])
    print('Skip vs eager',dict(Counter('faster' if d<0 else 'slower' if d>0 else 'tied'
          for _,_,row in results for d in [len(row[3][0])-len(row[2][0])])))
    return 'const schedules='+json.dumps(results,separators=(',',':'))+';'


if __name__=='__main__':
    counts = inject()
    require(counts['controls']==144 and counts['withdraw']==counts['repeat']==28,
            'coverage changed')
    require((ROOT/'cache-boundary.html').read_text().count(sweep())==1,'stale replay')
