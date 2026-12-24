"""Rebuild a response-lane counterexample and check its timing sensitivity."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.return_lane import audit
from verify.split_k import run, expected, compare

MODES = (None, 'panel', 'rr', 'spill')
CASE = ([[((i*41+j*17) % 256)-128 for j in range(12)] for i in range(3)],
        [[127-j*19, j-7] for j in range(12)], 4, 140)


def checked(args, **opts):
    job = run(*args, **opts)
    compare(job, expected(*args, **opts))
    if opts.get('lane') and job['events']:
        audit(job, opts['queue'], opts['posted'], opts['lane'])
    return job


def replay(lane='rr', delay=11, phase=0, reset=-1, trace=True):
    ready = '0001'[phase:]+'0001'[:phase]
    return checked(CASE, refill='dual', queue=(5,(1,),ready),
                   posted=('retain',10,(delay,),ready), lane=lane, reset=reset, trace=trace)


def study():
    grid, detail = [], []
    faster = equal = slower = clocks = 0
    for phase in range(4):
        rows = []
        for delay in range(1,65):
            jobs = [replay(mode,delay,phase) for mode in MODES]
            clocks += sum(j['cycles'] for j in jobs)
            row = [[j['cycles'],j['bytes']['R']] for j in jobs]
            rows.append(row)
            diff = row[2][0]-row[0][0]
            faster += diff<0
            equal += diff==0
            slower += diff>0
            if phase==0 and delay==11:
                for j in jobs:
                    detail.append(dict(lane=j.get('lane',[]),
                        panels=[i for i,e in enumerate(j['events']) if e[0]=='Q' and e[7]],
                        spills=[r[0] for r in j['returns']],
                        loads=[[i,e[0],e[2]] for i,e in enumerate(j['events'])
                               if e[0] in ('Y','K','R') and e[4]]))
        grid.append(rows)

    resets = stale = drain = 0
    for mode in MODES[1:]:
        baseline = replay(mode)
        for t in range(baseline['cycles']):
            job = replay(mode,reset=t)
            if (job['events'][:t]!=baseline['events'][:t] or job['events'][t][0]!='X'
                    or job['c']!=baseline['c'] or job['resets']!=1):
                raise ValueError((mode,t))
            clocks += job['cycles']
            resets += 1
            stale += job['stale']
            drain += sum(job['events'][i][0]=='D' and min(p,s)>=0 and fire
                         for i,p,s,_,fire in job['lane'])
    print('RR vs separate (faster/equal/slower)', faster,equal,slower)
    print('1024 runs +',resets,'resets,',clocks,'clocks,',stale,'stale,',drain,'drain contests')
    return dict(grid=grid,detail=detail)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    opts = parser.parse_args()
    data = 'const laneData = '+json.dumps(study(),separators=(',',':'))+';\n'
    path = ROOT/'examples/return_lane.js'
    if opts.check:
        if data != path.read_text():
            raise SystemExit('lane data changed')
    else:
        path.write_text(data)
