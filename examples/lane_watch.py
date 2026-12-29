"""Swap equal operands after bank arbitration, keeping their issue labels attached."""
from collections import Counter
from contextlib import contextmanager
from itertools import product
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.input_watch import EXE, audit, execute, matmul, replace_once, require


@contextmanager
def swapped():
    src = ROOT/'src'
    # Change the pair going into the mesh. Preserve each destination's q.
    target = '            if (advance) mesh.tick_pins(t,step,lanes);\n            // Elastic refill'
    body = replace_once((src/'stream.hpp').read_text(),target,'''            if (advance && step==1) {
                const char* side=std::getenv("INPUT_FAULT");
                const int i=side && side[0]=='B' ? cfg.size : 0;
                if (lanes[i].q>=0 && lanes[i+1].q>=0) {
                    std::swap(lanes[i].issued,lanes[i+1].issued);
                    std::swap(lanes[i].value,lanes[i+1].value);
                }
            }
'''+target)
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        path = Path(tmp)
        (path/'main.cpp').write_bytes((src/'main.cpp').read_bytes())
        (path/'stream.hpp').write_text('#include <cstdlib>\n'+body)
        exe = path/'swap'
        flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),*flags,
                        '-DARRAYSCOPE_FLIGHT','-I',src,path/'main.cpp','-o',exe],
                       check=True,timeout=120)
        yield exe


def compare(exe, job, d, side, skew, mode, mask, latency):
    opts = dict(old=job,new=job,size=d,reset=0,policy='tagged',pattern=latency,
                mode=mode,mask=mask,extra=('--skew-'+side.lower(),str(skew)))
    clean = execute(**opts,watch=2)
    interval,exact = [execute(**opts,exe=exe,watch=m,fault=side) for m in (1,2)]
    require(not audit(clean,job,job,0,exact=True) and clean['input_watch']['first'] is None,
            'unexpected clean alarm')
    require(clean['c']==matmul(*job),'incorrect reference matrix')
    a = audit(interval,job,job,0)
    b = audit(exact,job,job,0,exact=True)
    require(a==b and all(interval[k]==exact[k] for k in exact if k!='input_watch'),
            'monitor changed execution')
    clock = next(e['cycle'] for e in clean['trace'] if e['phase']=='mac' and e['step']==1)
    lane = 0 if side=='A' else d
    # Predict whether the first two lanes split from their flat bank addresses.
    bank = (d+(d//2)*skew)%2
    split = bank==1
    issues = next(e['issued'][lane:lane+2] for e in clean['boundary'] if e['cycle']==clock)
    x,y = issues
    require((x<y)==split and x<=y<clock,'wrong conflict prediction')
    require(b==([(clock,lane,x,y),(clock,lane+1,y,x)] if split else []),
            'swap not localized')
    return clean,interval,exact,clock,issues


def sweep(exe):
    cases = {}
    totals = Counter()
    for d,side,skew,mode,mask,latency in product(range(2,6),'AB',(0,1),('serial','elastic'),
                                                ('1','101','0001'),('1','3,1,6')):
        job = ([[1]*d for _ in range(d)],[[1]*d for _ in range(d)])
        base,old,new,t,(x,y) = compare(exe,job,d,side,skew,mode,mask,latency)
        require(old['input_watch']['first'] is None,'interval check changed')
        require(all(base[k]==new[k] for k in base if k not in ('boundary','input_watch')),
                'equal operands changed arithmetic or bus')
        if x==y:
            require(new==base,'identical input swap should be unobservable')
            totals['identical'] += 1
        else:
            summary = new['input_watch']
            require(summary['source_errors']==summary['bad_lanes']==2 and
                    summary['data_errors']==0 and summary['first']['cycle']==t and
                    summary['first']['expected_issue']==x and summary['first']['issued']==y,
                    'missed or late swap')
            totals['detected'] += 1
        if d==3 and side=='A' and latency=='1':
            events = []
            for e in base['trace']:
                now = e['cycle']
                reply = e.get('response')
                grants = [g[0] for g in e.get('grants',[]) if g[0]<2 and x<=now<=y]
                bus = reply['issued'] if reply and reply['issued'] in (x,y) else None
                if x<=now<=t:
                    events.append([now,grants,bus,bool(bus is not None and reply['ready'])])
            key = '/'.join((mode,mask,str(skew)))
            cases[key] = dict(events=events,clock=t,issues=[x,y],cycles=len(base['trace']),
                              errors=new['input_watch']['source_errors'])
    return totals,cases


if __name__=='__main__':
    with swapped() as exe:
        totals,cases = sweep(exe)
        job = ([[1,-2,3],[4,5,6],[7,8,9]],[[2,3,4],[-5,6,7],[8,9,10]])
        for side,skew in product('AB',(0,1)):
            base,old,new,t,_ = compare(exe,job,3,side,skew,'elastic','101','1')
            require(new['c']!=base['c'] and old['input_watch']['data_errors']==2 and
                    new['input_watch']['first']['cycle']==t,'distinct operand control failed')
    require(totals==dict(identical=96,detected=96) and len(cases)==12,'unexpected count')
    data = json.dumps(cases,separators=(',',':'),sort_keys=True)
    page = ROOT/'lane-watch.html'
    before,after = page.read_text().split('const cases=')
    _,rest = after.split(';',1)
    generated = before+'const cases='+data+';'+rest
    if sys.argv[1:]==['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv)==1 and page.read_text()==generated,'stale lane demo')
    print(dict(totals),len(cases),'captured comparisons')
