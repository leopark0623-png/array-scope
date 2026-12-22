"""Simulate an orphaned prefetch byte in a disposable C++ build."""
from pathlib import Path
import json
import os
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mutations import replace_once
from verify.edges import require
from verify.restart import Pair, anchors, args, calendar, CONFIG, reduce_pair


def seed():
    a = [[i*4+q-63 for q in range(4)] for i in range(7)]
    b = [[q+j-2 for j in range(6)] for q in range(4)]
    c = [[36+q-i for q in range(4)] for i in range(5)]
    d = [[0 if q==1 else 2+q-j for j in range(5)] for q in range(4)]
    reset, = anchors((a,b))
    return Pair((a,b),(c,d),reset)


def inject(folder):
    for name in ('main.cpp', *sorted(p.name for p in (ROOT/'src').glob('*.hpp'))):
        src = (ROOT/'src'/name).read_text()
        if name=='stream.hpp':
            src = replace_once(src,'    Panels staged;', '''    Panels staged;
    int orphan = 999;''')
            marker = '        port = Beat{};\n        staged = Panels{};'
            src = replace_once(src,marker,'''        if (port.panel=='A' && port.early && port.offset==0 &&
            port.bytes.size()>1 && cfg.read_ready[s.cycles%cfg.read_ready.size()]=='1')
            orphan = port.bytes[1];
''' + marker)
            marker = '            for (int i=0; i<first; ++i) v.push_back(std::int8_t(port.bytes[i]));'
            src = replace_once(src,marker,marker+'''
            if (orphan!=999 && port.panel=='A' && port.offset==0 && first>1) {
                v.at(1) = std::int8_t(orphan);
                orphan = 999;
            }''')
        (folder/name).write_text(src)
    exe = folder/'fault'
    compiler = shlex.split(os.environ.get('CXX','c++'))
    flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
    subprocess.run([*compiler,*flags,str(folder/'main.cpp'),'-o',str(exe)],check=True,timeout=120)
    return exe


def sweep(pair,original,clean,fault):
    _,origins,trace = calendar(pair.old,0,0,*CONFIG)
    length = len(trace)
    offset = len(original.old[0])-len(pair.old[0])
    rows = []
    for t in [*range(length+1),original.reset]:
        p = Pair(pair.old,pair.new,t)
        good,bad = p.run(clean),p.run(fault)
        require(p.audit(good) is None,'clean mismatch')
        err = p.audit(bad)
        source = observed = cycle = None
        match = t in anchors(pair.old)
        if match:
            p.witness(good,bad)
        if err:
            e = trace[t]
            require(t>0 and e['ready'] and e['early'] and e['panel']=='A'
                    and e['offset']==0 and not trace[t-1]['ready']
                    and trace[t-1]['data']==e['data'],'unexpected orphan')
            source = origins[e['target']][0]
            observed = err['sources']['A']['observed']
            cycle = err['cycle']
            require(err['generation']==1 and observed==pair.old[0][source][1]
                    and err['sources']['A']['coord']==[0,1],'wrong orphan')
            source += offset
        e = trace[t] if t<length else None
        action = 'finished' if e is None else e['phase']
        if e and e['valid']:
            action += ' / '+e['panel']+(' accepted' if e['ready'] else ' waiting')
        rows.append(dict(action=action,reset=t,clocks=len(good['trace']),generation=good['transaction']['generation'],
                         discarded=good['transaction']['discarded_bytes'],match=match,
                         source=source,observed=observed,cycle=cycle,
                         phase=good['trace'][t-1]['phase'] if 0<t<=length else '-'))
    require([r['reset'] for r in rows if r['match']]==[pair.reset],'unexpected reset sensitivity')
    return rows


def study(binary,fault):
    original = seed()
    best,report = reduce_pair(original,binary,fault)
    report['sweep'] = sweep(best,original,binary,fault)
    exposed = Pair(best.old,(best.new[0],[[2],[1],[4]]),best.reset)
    good,bad = exposed.run(binary),exposed.run(fault)
    require(exposed.audit(good) is None and (good['c'],bad['c'])==([[261]],[[186]]),
            'unmasking control changed')
    report['exposed'] = [good['c'][0][0],bad['c'][0][0]]
    report['args'] = args(best.reset)
    return best,report


def outputs(binary):
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        small,result = study(binary,inject(Path(tmp)))
        yield 'restart.txt',small.stdin()
        yield 'restart.js','const restart = '+json.dumps(result,separators=(',',':'))+';\n'


if __name__=='__main__':
    for name,body in outputs(ROOT/'build'/'arrayscope'):
        print(name,body)
