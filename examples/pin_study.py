"""Reproduce a transient accumulator fault across a retained update and retry."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory

from disturbance import capture, JOBS, ROOT, MASKS
from lookup import policies
from mutations import replace_once
from verify import edges, pins


def record(binary, pattern='01', key=(0,0,0), tick=None):
    return capture(binary,key,tick,repeat=6,prepare=True,dual=True,priority=True,
                   caps=policies()['pair'][1],masks=MASKS[:6]+(pattern,)+MASKS[7:],tap=True)


def inject():
    # Change the actual accumulator for one edge, then compensate before retirement.
    with TemporaryDirectory(dir=ROOT/'build') as folder:
        tmp = Path(folder)
        for name in ('main.cpp', *sorted(p.name for p in (ROOT/'src').glob('*.hpp'))):
            text = (ROOT/'src'/name).read_text()
            if name=='model.hpp':
                text = replace_once(text,'    void clear()', '''    void perturb(int delta) { grid[0].sum += delta; }
    void clear()''')
            if name=='stream.hpp':
                anchor = 'mesh.tick_cached(p.k,t,step,inputs);'
                text = replace_once(text,anchor,anchor+'''
                if (generation==2 && id==2 && step<2) mesh.perturb(step==0 ? 1 : -1);''')
            (tmp/name).write_text(text)
        flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
        compiler = shlex.split(os.environ.get('CXX','c++'))
        exe = tmp/'fault'
        subprocess.run([*compiler,*flags,tmp/'main.cpp','-o',exe],check=True,timeout=90)
        return record(exe)


def experiment(binary):
    clean = record(binary)
    bad = inject()
    edges.require({k:v for k,v in bad.items() if k!='inspection'}==
                  {k:v for k,v in clean.items() if k!='inspection'},'fault escaped into bus or output')
    normal,stimulus,_ = pins.replay(clean,JOBS)
    fault,packed,csv = pins.replay(bad,JOBS)
    edges.require(normal['first'] is None and normal['mismatches']==0 and stimulus==packed,
                  'baseline or stimulus changed')
    for result in (normal,fault):
        tap = result['tap']
        edges.require(not tap['input_errors'] and not tap['latch_errors'],'unexpected input error')
    issue = fault['stream']['issue']
    edges.require(issue and fault['mismatches']==1 and issue['cycle']==368 and
                  issue['fields']==['sum'] and issue['expected'][4]==6059 and
                  issue['observed'][4]==6060 and issue['sources']['B']['accepted']==365,
                  'transient moved or escaped')
    return [dict(fault,label='retry'),dict(normal,label='control')],packed,csv


def outputs(binary):
    recordings,_,_ = experiment(binary)
    yield 'retry-pins.js', 'window.retryPins='+json.dumps(recordings,separators=(',',':'))+';\n'


def export(folder):
    captures,packed,csv = experiment(ROOT/'build/arrayscope')
    fault = captures[0]
    first = fault['first']
    short = edges.witness(fault)
    # An isolated tile prefix loses bus history. Preserve the absolute map separately.
    tile = dict(size=fault['case']['size'],epochs=short['case']['epochs'][-1:])
    count = edges.validate(tile)
    start = first['clock']+1-count
    rows = [edges.HEADER]
    for row in csv.splitlines()[1:]:
        t,values = row.split(',',1)
        if start<=int(t)<=first['clock']:
            rows.append(f'{int(t)-start},{values}')
    reduced = '\n'.join(rows)+'\n'
    diff = edges.compare(tile,reduced)
    edges.require(diff['first']==dict(first,epoch=0,clock=count-1),'bad tile extraction')
    small = pins.vectors(tile)
    pins.verify_boundary(tile,small)
    folder.mkdir()
    for name,data in [('case.json',fault['case']),('map.json',fault['stream']),('tile.json',tile)]:
        (folder/name).write_text(json.dumps(data,indent=2)+'\n')
    for name,data in [('observed.csv',csv),('pins.txt',packed),('tile.csv',reduced),('tile.txt',small)]:
        (folder/name).write_text(data)
    print(json.dumps(dict(stream=fault['stream']['issue'],replay=first['clock'],tile=count-1)))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path,help='new output directory')
    export(parser.parse_args().folder)
