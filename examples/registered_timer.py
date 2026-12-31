"""Compare registered timer responses using the running C++ controller."""
from itertools import product
from pathlib import Path
import json
import subprocess
import sys

if __name__ == '__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from examples.late_feedback import ROOT, source, stationary, table
from examples.timer_fifo import PAIR, schedule

FIELDS = 'sample stored due age value discarded pause clocks left'.split()


def batches(c,records):
    payload = ''.join(' '.join(map(str,r))+'\n' for r in records)
    raw = subprocess.check_output([ROOT/'build/late-feedback','--registered'],
                                  input=source(c)+payload,text=True)
    rows = [dict(zip(FIELDS,map(int,line.split()),strict=True)) for line in raw.splitlines()]
    if len(rows)!=len(records):
        raise ValueError('incomplete replay')
    return rows


def grid(c):
    inputs = []
    cases = []
    for final,case in enumerate(PAIR):
        due = schedule(c,case)[2]
        for n,d,stride in product(range(5),range(1,5),(1,2,4,8)):
            # The first service edge can coincide with capture or fall
            # either side of the last opening for n queued replies.
            openings = (0,1,2,due-n*stride-1,due-n*stride,due-n*stride+1,due,due+1)
            for k,opening in enumerate(openings):
                if opening in openings[:k]:
                    continue
                cases.append((final,n,d,stride,opening))
                for move in (0,1):
                    inputs.append((d,move,n,opening,stride,*case,*PAIR[1-final]))
    rows = iter(batches(c,inputs))
    return {key:(next(rows),next(rows)) for key in cases}


def summary(grid):
    counts = []
    for depth in range(1,5):
        pairs = [pair for key,pair in grid.items() if key[2]==depth]
        admitted = [sum(pair[i]['stored'] for pair in pairs) for i in range(2)]
        delivered = [sum(pair[i]['age']>=0 for pair in pairs) for i in range(2)]
        delta = [r['clocks']-m['clocks'] for r,m in pairs]
        counts.append([depth,len(pairs),*admitted,*delivered,
                       sum(t>0 for t in delta),sum(t<0 for t in delta)])
    return counts


def edges(depth,move,events):
    payload = str(depth)+' '+ ' '.join(' '.join(map(str,event)) for event in events)+'\n'
    raw = subprocess.check_output([ROOT/'build/timer-fifo','--move' if move else '--reserve'],
                                  input=payload,text=True)
    return [list(map(int,r.split())) for r in raw.splitlines() if r!='end']


def demo(grid):
    # Keep the default workload fixed and expose the retirement boundary.
    cases = []
    for n,d,stride in product(range(1,5),range(1,5),(1,2,4,8)):
        for opening in (1,3702-n*stride,3703-n*stride):
            r,m = grid[0,n,d,stride,opening]
            cases.append([n,d,stride,opening,*[[x[f] for f in ('stored','age','pause','clocks')]
                                               for x in (r,m)]])
    events = [(0,0,0,10986,0),(0,1,1,-1,0),(0,0,0,10832,0),
              (0,0,1,-1,0),(0,0,1,-1,1)]
    return dict(cases=cases,example=[edges(1,i,events) for i in (0,1)])


if __name__=='__main__':
    results = grid((table(),stationary()))
    if sys.argv[1:]==['--json']:
        print(json.dumps(demo(results),separators=(',',':')))
    elif not sys.argv[1:]:
        print('slots cases admitted_R admitted_M on_time_R on_time_M faster_M slower_M')
        for row in summary(results):
            print(*row)
        print('R reserves the slot. M moves ownership.')
        for policy in results[0,1,1,1,1]:
            print(policy)
    else:
        sys.exit('usage: registered_timer.py [--json]')
