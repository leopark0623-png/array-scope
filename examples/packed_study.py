"""Compare a bad byte on the port with the same substitution inside the mesh."""
from dataclasses import replace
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
from verify.lineage import WrongRead, locate
from verify.residency import check
from verify.shrink import Case, execute, identity, reduce_case


def seed():
    a = tuple(tuple(37 if q==1 else i+q-9 for q in range(6)) for i in range(8))
    b = tuple(tuple(0 if q==1 and j==7 else j+q+1 for j in range(8)) for q in range(6))
    case = Case(a,b,(0,3,6,7,8,5,4,1,2),(),(),size=3,bandwidth=3,stage=9,stalls=1)
    r,w = case.counts()
    return replace(case,reads=(1,)*r,writes=(1,)*w)


def inject(folder,where):
    # A bitwise complement stays in signed INT8, including both endpoints.
    folder.mkdir()
    for name in ('main.cpp', *sorted(p.name for p in (ROOT/'src').glob('*.hpp'))):
        src = (ROOT/'src'/name).read_text()
        if where=='link' and name=='model.hpp':
            marker = '                if (pe.east.q < 0) continue;'
            src = replace_once(src,marker,marker+'''
                if (t.h==2 && t.w==2 && t.a_hit && r==1 && c==1 && pe.east.q==1)
                    pe.east.value = -1-pe.east.value;''')
        if where=='port' and name=='stream.hpp':
            marker = '            port.bytes.push_back(left ? p.a[t.i+x/p.k][x%p.k] : p.b[x/t.w][t.j+x%t.w]);'
            src = replace_once(src,marker,'''        {
            int value = left ? p.a[t.i+x/p.k][x%p.k] : p.b[x/t.w][t.j+x%t.w];
            if (left && t.i+x/p.k==p.m-1 && x%p.k==1) value = -1-value;
            port.bytes.push_back(value);
        }''')
        (folder/name).write_text(src)
    exe = folder/'fault'
    compiler = shlex.split(os.environ.get('CXX','c++'))
    flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
    subprocess.run([*compiler,*flags,str(folder/'main.cpp'),'-o',str(exe)],check=True,timeout=120)
    return exe


def capture(binary,case):
    return json.loads(subprocess.check_output([binary,*case.args()],input=case.stdin(),
                                              text=True,timeout=10))


def study(binary,folder):
    link = inject(folder/'link','link')
    original = seed()
    single,_ = reduce_case(original,lambda case: execute(link,case),aligned=False)
    small,history = reduce_case(original,lambda case: execute(link,case))
    key = identity(original,history[0]['first'])
    if key!=identity(small,history[-1]['first']):
        raise ValueError('changed source identity')
    port = inject(folder/'port','port')
    results = []
    for case in (original,single,small):
        clean = execute(binary,case)
        bad = execute(link,case)
        if clean['first'] or not clean['output_matches'] or not bad['output_matches']:
            raise ValueError('expected only a masked link failure')
        jobs = [(case.a,case.b)]
        wire = capture(port,case)
        first = check(wire,jobs,case.path)['mismatches'][0]
        try:
            locate(wire,jobs,case.path)
        except WrongRead as err:
            wrong = err.source
        else:
            raise ValueError('input error was missed')
        fault = bad['first']
        source = fault['sources']['A']
        if (wrong['coord']!=source['coord'] or wrong['byte']!=source['observed']
                or wrong['expected']!=source['byte'] or wrong['accepted']!=source['accepted']
                or wrong['lane']!=source['lane'] or first['cycle']>=fault['cycle']
                or wire['c']==capture(binary,case)['c']):
            raise ValueError('inconsistent input and link controls')
        # Extract actual lane and register snapshots for all three builds.
        samples = {}
        runs = dict(clean=capture(binary,case),port=wire,link=capture(link,case))
        for name,run in runs.items():
            beat = run['trace'][source['accepted']]
            raw = bytes.fromhex(beat['data'])
            macs = [f for f in run['inspection'] if f['tile']==fault['tile']
                    and f['cycle']<=fault['cycle'] and run['trace'][f['cycle']]['phase']=='mac']
            prev,now = macs[-2:]
            upstream = prev['cells'][3][1]
            downstream = now['cells'][4][1]
            data = list(int.from_bytes(bytes([x]),'little',signed=True) for x in raw)
            if (data[source['lane']]!=upstream or upstream!=(-38 if name=='port' else 37)
                    or downstream!=(37 if name=='clean' else -38)
                    or now['cycle']!=fault['cycle'] or now['cells'][4][3]!=0):
                raise ValueError('inconsistent replay snapshot')
            samples[name] = dict(bytes=data,upstream=upstream,downstream=downstream,
                                 prev=prev['cycle'],cells=now['cells'],
                                 changed=sum(x!=y for row,ref in zip(run['c'],runs['clean']['c'])
                                             for x,y in zip(row,ref)))
        results.append(dict(link=bad,port=wrong,port_first=first,axes=case.labels(),
                            samples=samples,path=case.path))
    if [x['link']['cycles'] for x in results]!=[334,218,68] or small.shape!=(5,3,5):
        raise ValueError('reduction regression')
    return small,dict(original_term=key[:3],cell=key[3:5],lanes=key[5:],
                      args=small.args(),cases=results)


def outputs(binary):
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        small,result = study(binary,Path(tmp))
        yield 'packed.txt',small.stdin()
        yield 'packed.js','const packed = '+json.dumps(result,separators=(',',':'))+';\n'


if __name__=='__main__':
    for name,body in outputs(ROOT/'build'/'arrayscope'):
        print(name)
        print(body)
