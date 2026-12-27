"""Replay one coupled run with separate arithmetic and recording faults."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.payload import control
from examples.visibility import workload, scenario, reference, measure, run, require
from verify.cell_trace import arithmetic, verdict
from verify.split_k import expected as calendar

TAP = ROOT/'build'/'cell-trace'
DATA = ROOT/'examples'/'cell_trace-data.js'
MODES = ('clean','lane','gap','both')


def mutant(folder):
    """Only in a temporary build, zero-extend a signed west byte on one MAC."""
    src = Path(folder)/'src'
    shutil.copytree(ROOT/'src',src)
    header = src/'model.hpp'
    old = 'pe.sum += pe.east.value * pe.south.value;'
    new = '''const int left = r==1 && c==1 && pe.east.q==1
                    ? static_cast<unsigned char>(pe.east.value) : pe.east.value;
                pe.sum += left * pe.south.value;'''
    code = header.read_text()
    require(code.count(old)==1,'mutation site changed')
    header.write_text(code.replace(old,new))
    binary = src/'model'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O2',
                    '-DARRAYSCOPE_COUPLED','-DARRAYSCOPE_RESIDUE22','-DARRAYSCOPE_CELL_TRACE',
                    str(src/'split_k.cpp'),'-o',str(binary)],check=True)
    return binary


def collect(source,cfg,binary=None):
    args,opts,_ = source
    gold = calendar(*args,**opts)
    _,_,pairs,depths = opts['replace']
    expected = list(reference(args,opts,cfg))
    clean = measure(*source,cfg,TAP)
    require(expected==clean['beats'],'byte oracle disagrees')
    require({k:v for k,v in clean.items() if k!='updates'}==measure(*source,cfg),
            'probe perturbed the run')
    cases = [clean]
    if binary:
        bad = run(*args,**opts,observe='data',binary=binary,capture=cfg.prefix(),
                  service=cfg.service,peer=cfg.peer,sink_bits=8)
        for key in clean.keys()-{'updates','events','c'}:
            require(clean[key]==bad[key],f'unexpected side effect in {key}')
        cases.append(bad)
    paths = [arithmetic(job,gold,*pairs[-1],depths[-1]) for job in cases]
    trace = clean['coupled']
    owner = len(pairs)
    record = [[t,*expected[t]] for t,r in enumerate(trace) if r[6]==owner]
    require(len(record)>=4 and record[-1][3:]==[1,1],'missing final descriptor')
    # Loss in the observer after the handshake cannot feed back to the mesh.
    gap = expected.copy()
    for t,*_ in record:
        gap[t] = [-1,0,0,0]
    result = dict(paths=paths, record=record, clocks=len(trace),
                  install=next(t for t,r in enumerate(trace) if r[12]==owner),
                  publish=clean['publication_clocks']-1,
                  holds=clean['publication_clocks']-len(clean['events']))
    return result,expected,gap


def summarize(data,expected,gap,mode,through):
    require(mode in MODES and type(through) is int and 0<=through<len(expected),'invalid replay')
    paths = data['paths'][int(mode in ('lane','both'))]
    observed = gap if mode in ('gap','both') else expected
    return verdict(paths,expected,observed[:through+1])


def inputs(paced):
    source = workload()
    if not paced:
        return source
    args,opts,_ = source
    opts = dict(opts,masks=('1','001','0001'))
    gold,_ = control(args,opts)
    return args,opts,gold


def generate(binary):
    for paced,capacity in ((False,2),(False,8),(True,2),(True,8)):
        source = inputs(paced)
        cfg = replace(scenario(8,(75,88)),words=capacity)
        data,expected,gap = collect(source,cfg,binary)
        data['outcomes'] = {}
        for mode in MODES:
            v = summarize(data,expected,gap,mode,len(expected)-1)
            wrong = mode in ('lane','both')
            lost = mode in ('gap','both')
            require(v['wrong']==([3] if wrong else []) and
                    v['first']==((99 if paced else 73)+data['holds'] if wrong else None) and
                    v['descriptor']['first']==(113 if lost else None),'unexpected verdict')
            data['outcomes'][mode] = v
        yield str(capacity)+('p' if paced else ''),data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    p.add_argument('--fault',choices=MODES)
    p.add_argument('--ring',type=int,choices=(2,8))
    p.add_argument('--paced',action='store_true')
    p.add_argument('--through',type=int)
    p.add_argument('--cell',type=int,choices=range(6))
    args = p.parse_args()
    if args.fault:
        if args.write:
            p.error('cannot write fixtures during replay')
        cfg = replace(scenario(8,(75,88)),words=args.ring or 2)
        with TemporaryDirectory() as folder:
            binary = mutant(folder) if args.fault in ('lane','both') else None
            data,expected,gap = collect(inputs(args.paced),cfg,binary)
        stop = args.through if args.through is not None else len(expected)-1
        if not 0<=stop<len(expected):
            p.error(f'expected a clock from 0 through {len(expected)-1}')
        cell = args.cell if args.cell is not None else 3
        path = data['paths'][-1][cell]
        print(json.dumps(dict(through=stop,cell=cell,events=[e for e in path if e[0]<=stop],
                              verdict=summarize(data,expected,gap,args.fault,stop)),indent=2))
        return
    if args.paced or any(x is not None for x in (args.through,args.ring,args.cell)):
        p.error('specify --fault for a replay')
    with TemporaryDirectory() as folder:
        results = dict(generate(mutant(folder)))
    js = 'const cellTrace = '+json.dumps(results,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js)
    require(DATA.read_text()==js,'stale cell trace')
    for capacity,row in results.items():
        print(capacity,row['outcomes'])


if __name__=='__main__':
    main()
