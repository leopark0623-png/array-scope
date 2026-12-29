"""Replay one byte swap per run. Keep all tags and bank traffic intact."""
from collections import Counter
from contextlib import contextmanager
from itertools import combinations
from copy import deepcopy
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.input_watch import execute, audit, matmul, replace_once, require
from verify.swap import predict, sites


@contextmanager
def selector():
    src = ROOT/'src'
    target = '            if (advance) mesh.tick_pins(t,step,lanes);\n            // Elastic refill'
    injection = """            if (advance) {
                int clock, a, b;
                const char* fault=std::getenv("INPUT_FAULT");
                if (fault && std::sscanf(fault,"%d,%d,%d",&clock,&a,&b)==3 && clock==s.cycles) {
                    if (a>=b || lanes.at(a).q<0 || lanes.at(b).q<0)
                        throw std::logic_error("bad swap");
                    std::swap(lanes[a].value,lanes[b].value);
                    ++swaps;
                }
            }
"""
    code = replace_once((src/'stream.hpp').read_text(),target,injection+target)
    code = replace_once(code,'InputWatch input_watch;', 'InputWatch input_watch; int swaps=0;')
    report = 'if (cfg.check_inputs) input_watch.report(o,s.cycles);'
    code = replace_once(code,report,'if (swaps!=1) throw std::logic_error("missed swap");\n        '+report)
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        path = Path(tmp)
        (path/'stream.hpp').write_text('#include <cstdio>\n#include <cstdlib>\n'+code)
        (path/'main.cpp').write_bytes((src/'main.cpp').read_bytes())
        exe = path/'swap'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),
                        *shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2')),
                        '-DARRAYSCOPE_FLIGHT','-I',src,path/'main.cpp','-o',exe],
                       check=True,timeout=120)
        yield exe


def stimulus(d, k, sign, extension):
    a = [[i+1]*k for i in range(d+1)]
    b = [[sign*(j+1) for j in range(d+1)] for _ in range(k)]
    if extension=='row':
        a.append([1]*k)
    elif extension in ('zero','column','coded'):
        for row in b:
            row.append(-(d+2) if extension=='coded' else int(extension=='column'))
    else:
        require(extension=='bare','unknown extension')
    return a,b


def baseline(job,d,slow):
    opts = dict(old=job,new=job,reset=0,size=d,watch=3,mask='0001' if slow else '101')
    if slow:
        opts.update(pattern='3,1,6',mode='serial',policy='drain',
                    extra=('--stalls','1','--read-ready','101','--write-ready','01'))
    run = execute(**opts)
    require(not audit(run,job,job,0,labels=True) and not run['input_watch']['bad_lanes']
            and run['c']==matmul(*job),'bad control')
    clocks = {}
    for tap in run['boundary']:
        t = tap['cycle']
        e = run['trace'][t]
        for x,y in combinations([i for i,(q,_) in enumerate(tap['lanes']) if q>=0],2):
            key = e['tile'],e['step'],x,y
            require(key not in clocks,'repeated site')
            clocks[key] = t
    require(sorted(clocks)==sorted(sites(job,d)),'site coverage mismatch')
    return opts,run,clocks


def inject(exe,control,site):
    opts,ref,clocks = control
    job,d = opts['old'],opts['size']
    _,_,x,y = site
    t = clocks[site]
    values,delta = predict(job,d,site)
    result = execute(**opts,exe=exe,fault=f'{t},{x},{y}')
    require(not audit(result,job,job,0,labels=True),'issue changed')
    require(result['stats']==ref['stats'] and result['responses']==ref['responses'],
            'schedule cost changed')
    # The only change at the input boundary must be this exact byte swap.
    taps = deepcopy(ref['boundary'])
    pins = next(p['lanes'] for p in taps if p['cycle']==t)
    require((pins[x][1],pins[y][1])==values,'wrong initial bytes')
    pins[x][1],pins[y][1] = values[::-1]
    require(taps==result['boundary'],'unexpected boundary changes')
    w = result['input_watch']
    require(w['lane_errors']==w['source_errors']==0,'tag moved')
    expected = [row[:] for row in ref['c']]
    for (i,j),change in delta.items():
        expected[i][j] += change
    require(expected==result['c'],f'wrong matrix at {site}')
    if values[0]==values[1]:
        require(result==ref,'identical bytes left evidence')
        return 'equal',result
    require(w['bad_lanes']==w['data_errors']==2 and w['first']['cycle']==t and
            w['first']['lane']==x,'incorrect first alarm')
    return ('visible' if delta else 'hidden'),result


def sweep(exe):
    totals = {key:Counter() for key in ('same','bare','zero','row','column','coded','mixed')}
    captures = []
    for slow in (False,True):
        for d,k in ((2,2),(3,3),(4,2)):
            for group in ('same','bare','zero','row','column','coded'):
                ext = 'bare' if group=='same' else group
                job = stimulus(d,k,1 if group=='same' else -1,ext)
                control = baseline(job,d,slow)
                _,ref,clocks = control
                if group=='bare':
                    original = ref['c']
                # Keep the original pair at the corner, plus counts over ALL
                # simultaneous pairs including those created by the extension.
                local = Counter()
                corner = {}
                for site in clocks:
                    kind,run = inject(exe,control,site)
                    local[kind] += 1
                    tile,q,x,y = site
                    if tile==2 and (x,y)==(0,d):
                        corner[q] = kind,run
                totals[group].update(local)
                if group=='same':
                    continue
                require(sorted(corner)==list(range(k)),'missing corner swap')
                if group in ('row','coded'):
                    require(local['visible']==len(clocks),'unobserved extended site')
                for q,(kind,run) in sorted(corner.items()):
                    site = 2,q,0,d
                    exposed = ext in ('row','column','coded')
                    require(kind==('visible' if exposed else 'hidden'),'extension failed')
                    clean,bad = ref['c'],run['c']
                    require([r[:d+1] for r in bad[:d+1]]==original and
                            [r[:d+1] for r in clean[:d+1]]==original,
                            'original region changed')
                    stats = run['stats']
                    captures.append(dict(d=d,q=q,k=k,slow=slow,ext=ext,clock=clocks[site],
                                         cycles=stats['cycles'],read=stats['read_bytes'],
                                         write=stats['write_bytes'],clean=clean,bad=bad,
                                         visible=local['visible'],sites=len(clocks),
                                         errors=run['input_watch']['data_errors']))
        mixed = ([[-128,2,0],[0,127,-1],[2,2,-7]],[[1,0],[-2,-128],[0,127]])
        control = baseline(mixed,2,slow)
        for site in control[2]:
            kind,_ = inject(exe,control,site)
            totals['mixed'][kind] += 1
    return {key:dict(v) for key,v in totals.items()},captures


if __name__=='__main__':
    with selector() as exe:
        counts,runs = sweep(exe)
    print(counts,len(runs),'matched runs')
    require(counts==dict(same=dict(equal=56,visible=156),bare=dict(visible=198,hidden=14),
                         zero=dict(visible=250,hidden=14),column=dict(visible=256,equal=8),
                         row=dict(visible=264),coded=dict(visible=264),
                         mixed=dict(hidden=6,visible=32,equal=4)) and len(runs)==70,
            'unexpected fault coverage')
    page = ROOT/'lane-watch.html'
    data = json.dumps(runs,separators=(',',':'),sort_keys=True)
    prefix,tail = page.read_text().split('const runs=')
    generated = prefix+'const runs='+data+';'+tail.split(';',1)[1]
    if sys.argv[1:]==['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv)==1 and generated==page.read_text(),'stale replay')
