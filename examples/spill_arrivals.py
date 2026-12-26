"""Exercise posted spill traffic while a trace write blocks installation."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys
import subprocess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.payload import experiment
from verify.coupled import BINARY,Capture,measure
from verify.diagnose import diagnose,require
from verify.handoff import make_plan
from verify.spill_arrivals import simulate
from verify.posted import JobDelays
from verify.split_k import compare,expected,run

PATTERNS = ((48,40,44,38),(48,46,44,42),(32,),(64,),(12,22,40,52))
DEFAULT = Capture(1,0,64)


def workload(edge=26,delays=PATTERNS[0],mask='1',slots=4):
    shape = (2,4,4,2)
    args,opts = experiment([shape]*2,(edge,),tags=(2,4,1))
    # Opposite signs expose contamination even though both jobs share addresses.
    a,b = opts['replace'][2][0]
    opts['replace'][2][0] = ([[-x for x in row] for row in a],b)
    opts['posted'] = ('guarded',slots,delays,mask)
    return (*args[:3],8*slots+12),opts


def baseline(args,opts):
    base = run(*args,**opts,observe='data')
    compare(base,expected(*args,**opts))
    audit = diagnose(base,opts['posted'][1],'both',make_plan(args,opts),require_data=True)
    require('healthy' in audit['candidates'],'bad baseline')
    return base


def boundary(args,opts,cfg,job,binary):
    # Exercise the first illegal depth in the C++ path, including zero.
    peak = max(job['backlog'])
    if peak<opts['posted'][1]:
        tight = simulate(args,opts,cfg,peak,binary)
        require(tight==job,'capacity changed legal execution')
    if peak:
        t = job['backlog'].index(peak)
        try:
            run(*args,**opts,observe='data',capture=cfg.prefix(),binary=binary,
                return_buffer=peak-1,capture_errors=True)
        except subprocess.CalledProcessError as err:
            require(err.returncode==3 and err.stderr.strip()==f'return buffer overflow at clock {t}',
                    'wrong overflow edge')
        else:
            raise ValueError('missed overflow')


def witnesses(binary):
    for args,opts,cfg in [(*workload(),DEFAULT),(*workload(delays=PATTERNS[1]),DEFAULT),
                          (*workload(36,JobDelays(((1,48),(2,3)))),Capture(1,0,96))]:
        old = measure(args,opts,baseline(args,opts),cfg,binary)
        job = simulate(args,opts,cfg,4,binary)
        trace = job['coupled']
        enabled = [i for i,r in enumerate(trace) if r[19]]
        held = [i for i,r in enumerate(trace) if r[20] and not r[19]]
        old_tags = {r[1] for r in job['returns'] if r[4]}
        yield dict(start=held[0],stop=held[-1]+1,
                   arrivals=[[t,k] for t,k in job['arrivals'] if k in old_tags],
                   retire=[[enabled[r[0]],r[1]] for r in job['returns'] if r[4]],
                   levels=job['backlog'],paused=old['publication_clocks'],
                   live=job['publication_clocks'])


def sweep(binary):
    counts = Counter()
    rows = []
    for edge,delays,mask in product((22,26,30),PATTERNS,('1','101','1001')):
        args,opts = workload(edge,delays,mask)
        base = baseline(args,opts)
        for latency,stage in product((12,32,48,64,80),(0,1)):
            cfg = Capture(1,stage,latency)
            paused = measure(args,opts,base,cfg,binary)
            live = simulate(args,opts,cfg,4,binary)
            require(live['c']==paused['c']==[-96,39,-54,-14,-54,39,-96,35],'matrix mismatch')
            boundary(args,opts,cfg,live,binary)
            times = [j['publication_clocks'] for j in (paused,live)]
            peak = max(live['backlog'])
            during = [t for t,_ in live['arrivals'] if not live['coupled'][t][19]]
            counts['pairs'] += 1
            counts['held arrivals'] += len(during)
            counts['hit'] += bool(during)
            counts['peak '+str(peak)] += 1
            counts['clocks'] += sum(len(j['coupled']) for j in (paused,live))
            counts['earlier' if times[0]>times[1] else 'tie' if times[0]==times[1] else 'later'] += 1
            rows.append([edge,list(delays),mask,latency,stage,*times,peak,len(during)])
    print(dict(counts))
    require(counts==Counter(pairs=450,clocks=124102,hit=100,earlier=178,tie=272,
              **{'held arrivals':337,'peak 0':118,'peak 1':200,'peak 2':50,
                 'peak 3':18,'peak 4':64}),'changed sweep')
    return rows


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary',type=Path,default=BINARY)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    rows = sweep(args.binary)
    data = 'const spillArrivalsData = '+json.dumps(list(witnesses(args.binary)),separators=(',',':'))+';\n'
    path = ROOT/'examples'/'spill_arrivals-data.js'
    if args.write:
        path.write_text(data)
    require(path.read_text()==data,'stale spill_arrivals data')
    print('Reset, delays, ready, trace latency, stage, paused, independent, peak, arrivals during hold')
    print(max(rows,key=lambda r:r[5]-r[6]))
    print(min(rows,key=lambda r:r[5]-r[6]))
