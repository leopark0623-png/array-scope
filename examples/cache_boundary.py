"""Force one redundant input fetch in a temporary copy of the C++ stream."""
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
from verify.cadence import audit, tiled
from verify.edges import require

SHAPES = [(5,3,7),(9,4,10)]


@contextmanager
def faulty():
    src = ROOT/'src'
    # Drop one hit after reservation. Keep the real transfer, backpressure,
    # compute and write paths intact. Only used for jobs without reset.
    body = replace_once((src/'stream.hpp').read_text(),'            cache.reserve(t,inputs);',
        '''            cache.reserve(t,inputs);
            if (id==std::atoi(std::getenv("DROP_VISIT"))) {
                if (*std::getenv("DROP_PANEL")=='A' && t.a_hit) {
                    inputs.a.clear();
                    tiles[id].a_hit = false;
                } else if (*std::getenv("DROP_PANEL")=='B' && t.b_hit) {
                    inputs.b.clear();
                    tiles[id].b_hit = false;
                } else throw std::logic_error("no hit to drop");
            }''')
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        path = Path(tmp)
        (path/'stream.hpp').write_text('#include <cstdlib>\n'+body)
        (path/'main.cpp').write_bytes((src/'main.cpp').read_bytes())
        exe = path/'drop'
        flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),*flags,
                        '-DARRAYSCOPE_FLIGHT','-I',src,path/'main.cpp','-o',exe],
                       check=True,timeout=120)
        yield exe


def execute(job,layout,policy,exe=EXE,visit=-1,panel='-',watch=2):
    size,cache,order = layout
    width,read,write,reset,stalls = policy
    args = [exe,*'--resume 1 --trace 1 --sum-guard 13'.split(),
            '--check-advance',str(watch),'--size',str(size),'--cache',str(cache),
            '--bandwidth',str(width),'--read-ready',read,'--write-ready',write,
            '--stalls',str(int(stalls))]
    args += ['--path',','.join(map(str,order))] if isinstance(order,list) else ['--order',order]
    if reset>=0:
        args += ['--reset-at',str(reset)]
    proc = subprocess.check_output(args,input=encode(*job),text=True,timeout=10,
                                   env=dict(os.environ,DROP_VISIT=str(visit),DROP_PANEL=panel))
    got = json.loads(proc)
    require(got['c']==matmul(*job),'wrong result')
    require(got['flight']['trigger']==-1,'unexpected arithmetic alarm')
    if watch:
        audit(got,*job,*policy,13,layout=layout)
    return got


def cases():
    rng = Random(213)
    for shape in SHAPES:
        job = operands(*shape,rng)
        for order in ('row','snake','col'):
            for cap in (2,3,6):
                for width in (3,8):
                    yield job,(4,cap,order),(width,'001','01',-1,True)


def window(run,t):
    actions = {clock:'+' if enable else 'H'
               for clock,_,_,enable,_ in run['flight']['samples']}
    def event(i):
        row = run['trace'][i]
        if i in actions:
            return actions[i]
        return row['panel'] if row['ready'] else row['panel'].lower()
    return [run['stats']['cycles'],run['stats']['read_bytes'],
            ''.join(event(i) for i in range(t-3,min(t+8,len(run['trace']))))]


def experiment():
    counts = Counter()
    demos = {}
    with faulty() as exe:
        for job,layout,policy in cases():
            plan = list(tiled(*job,*policy,*layout))
            clean = execute(job,layout,policy)
            require(clean['advance_watch']['first'] is None,'false alarm')
            require(clean==execute(job,layout,policy,exe),'control drift')
            counts['clean'] += 1
            for v in range(1,plan[-1][-1]+1):
                clocks = [t for t,event in enumerate(plan) if event[-1]==v]
                reads = {plan[t][2] for t in clocks if plan[t][2] in 'AB'}
                for panel in sorted({'A','B'}-reads):
                    got = execute(job,layout,policy,exe,v,panel)
                    # Dropping a B hit still permits a normal A read.
                    t = next(t for t in clocks if panel=='A' or plan[t][2]!='A')
                    first = got['advance_watch']['first']
                    require(first and first['cycle']==t and got['trace'][t]['panel']==panel,
                            'incorrect first divergence')
                    counts[first['field']] += 1
                    counts['blocked'] += int(not got['trace'][t]['ready'])
                    counts['extra_bytes'] += got['stats']['read_bytes']-clean['stats']['read_bytes']
                    delta = len(got['trace'])-len(clean['trace'])
                    if delta==0:
                        extra = got['stats']['read_bytes']-clean['stats']['read_bytes']
                        saved = clean['stats']['blocked']-got['stats']['blocked']
                        require(saved==(extra+policy[0]-1)//policy[0],'unexplained latency')
                        counts['same_time'] += 1
                    label = 'hidden' if not delta else 'both' if not reads else 'single'
                    if label not in demos or len(clean['trace'])<demos[label]['base'][0]:
                        demos[label] = dict(shape=[len(job[0]),len(job[1]),len(job[1][0])],
                            layout=layout,width=policy[0],visit=v,panel=panel,clock=t,
                            base=window(clean,t),changed=window(got,t))
    print(dict(counts))
    require(counts==Counter(clean=36,panel=82,action=128,blocked=157,extra_bytes=2426,
                            same_time=19),'unexpected coverage')
    return 'const cases='+json.dumps(demos,separators=(',',':'))+';'



if __name__=='__main__':
    require((ROOT/'cache-boundary.html').read_text().count(experiment())==1,'stale replay')
