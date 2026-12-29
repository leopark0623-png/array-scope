"""Compare swaps of whole operands and swaps of data bytes alone."""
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
from examples.input_watch import audit, execute, matmul, replace_once, require


@contextmanager
def swapped():
    src = ROOT/'src'
    # Change the pair going into the mesh. Preserve each destination's q.
    target = '            if (advance) mesh.tick_pins(t,step,lanes);\n            // Elastic refill'
    body = replace_once((src/'stream.hpp').read_text(),target,'''            if (advance && step==1) {
                const char* side=std::getenv("INPUT_FAULT");
                const std::string fault=side ? side : "";
                const int i=fault[0]=='B' ? cfg.size : 0;
                if (cfg.size>=2 && lanes[i].q>=0 && lanes[i+1].q>=0) {
                    if (fault.size()==2 && fault[1]=='L')
                        std::swap(lanes[i].original_lane,lanes[i+1].original_lane);
                    if (fault.size()!=2 || fault[1]!='V')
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
    baseline = execute(**opts,watch=3)
    routed,fixed = [execute(**opts,exe=exe,watch=3,fault=side+kind) for kind in 'LV']
    require(not audit(baseline,job,job,0,labels=True) and
            not baseline['input_watch']['bad_lanes'],'false lane alarm')
    require(audit(routed,job,job,0,labels=True)==b and not audit(fixed,job,job,0,labels=True),
            'unexpected issue mismatch')
    for ref,test in ((clean,baseline),(exact,routed),(exact,fixed)):
        require(all(ref[k]==test[k] for k in ref if k not in ('input_watch','boundary')),
                'labels affected execution')
    report = routed['input_watch']
    first = report['first']
    require(report['bad_lanes']==report['lane_errors']==2 and
            report['source_errors']==2*split and first['cycle']==clock and
            first['lane']==lane and first['source_lane']==lane+1,'wrong route witness')
    require(fixed['input_watch']['lane_errors']==fixed['input_watch']['source_errors']==0,
            'labels moved during byte swap')
    return clean,interval,exact,clock,issues,baseline,routed,fixed


def probe_swap(exe, d, side, skew, mode, mask, latency, t):
    # Distinguish A rows and B columns without changing any bank addresses.
    probe = ([[i+1]*d for i in range(d)],[list(range(1,d+1)) for _ in range(d)])
    opts = dict(old=probe,new=probe,size=d,reset=0,policy='tagged',pattern=latency,
                mode=mode,mask=mask,extra=('--skew-'+side.lower(),str(skew)),watch=3)
    normal = execute(**opts)
    fault = execute(**opts,exe=exe,fault=side+'V')
    require(not audit(normal,probe,probe,0,labels=True) and
            not normal['input_watch']['bad_lanes'] and normal['c']==matmul(*probe),
            'probe failed without injection')
    require(not audit(fault,probe,probe,0,labels=True) and fault['c']!=normal['c'] and
            fault['input_watch']['bad_lanes']==fault['input_watch']['data_errors']==2 and
            fault['input_watch']['first']['cycle']==t and
            fault['input_watch']['source_errors']==fault['input_watch']['lane_errors']==0,
            'distinct probe failed')
    # The first row (or column) gains one term, the second loses one.
    sums = [d*(i+1)+(1 if i==0 else -1 if i==1 else 0) for i in range(d)]
    expected = [[sums[i]*(j+1) if side=='A' else sums[j]*(i+1)
                 for j in range(d)] for i in range(d)]
    require(fault['c']==expected,'incorrect faulty matrix')
    return normal,fault


def sweep(exe):
    cases = {}
    totals = Counter()
    for d,side,skew,mode,mask,latency in product(range(2,6),'AB',(0,1),('serial','elastic'),
                                                ('1','101','0001'),('1','3,1,6')):
        job = ([[1]*d for _ in range(d)],[[1]*d for _ in range(d)])
        base,old,new,t,(x,y),baseline,routed,fixed = compare(exe,job,d,side,skew,mode,mask,latency)
        require(old['input_watch']['first'] is None,'interval check changed')
        require(all(base[k]==new[k] for k in base if k not in ('boundary','input_watch')),
                'equal operands changed arithmetic or bus')
        require(fixed==baseline and routed['input_watch']['data_errors']==0,
                'identical byte swap became visible')
        totals['routed'] += 1
        normal,fault = probe_swap(exe,d,side,skew,mode,mask,latency,t)
        for check in (normal,fault):
            require(len(check['trace'])==len(base['trace']) and
                    [(e['cycle'],e['issued']) for e in check['boundary']]==
                    [(e['cycle'],e['issued']) for e in base['boundary']],
                    'probe changed issue or advance timing')
        totals['probe'] += 1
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
            def pins(run):
                return next(e for e in run['boundary'] if e['cycle']==t)

            def origins(run):
                return pins(run)['source_lanes'][:2]

            def values(run):
                return [value for _,value in pins(run)['lanes'][:2]]

            require(origins(fault)==origins(fixed) and values(fixed)==values(routed),
                    'inconsistent replay')

            cases[key] = dict(sources=origins(routed),fixed=origins(fixed),
                              ones=values(fixed),before=values(normal),after=values(fault),
                              lane_errors=routed['input_watch']['lane_errors'],
                              byte_errors=fixed['input_watch']['bad_lanes'],
                              probe_errors=fault['input_watch']['data_errors'],
                              probe=[normal['c'][0][0],fault['c'][0][0]],
                              events=events,clock=t,issues=[x,y],cycles=len(base['trace']),
                              errors=new['input_watch']['source_errors'])
    return totals,cases


if __name__=='__main__':
    with swapped() as exe:
        totals,cases = sweep(exe)
        job = ([[1,-2,3],[4,5,6],[7,8,9]],[[2,3,4],[-5,6,7],[8,9,10]])
        for side,skew in product('AB',(0,1)):
            base,old,new,t,_,_,routed,fixed = compare(exe,job,3,side,skew,'elastic','101','1')
            require(new['c']!=base['c'] and old['input_watch']['data_errors']==2 and
                    new['input_watch']['first']['cycle']==t and
                    routed['input_watch']['data_errors']==fixed['input_watch']['bad_lanes']==2,
                    'distinct operand control failed')
    require(totals==dict(identical=96,detected=96,routed=192,probe=192) and len(cases)==12,'unexpected count')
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
