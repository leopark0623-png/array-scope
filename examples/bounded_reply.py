"""Compare ordered retirement with one permitted pass per write."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.split_reply import PROGRAM, MATRIX, Capture, JobDelays, workload
from verify.diagnose import require
from verify.spill_arrivals import simulate

# Reset, grant mask, old read delay, replacement write/read delays, capture delay.
FAST = (35,'10000000001',64,1,1,12)
LIMIT = (38,'10000',1,4,1,12)
SLOW = (45,'10000',1,18,2,12)


def replay(case=FAST):
    edge,mask,old,write,read,delay = case
    args,opts = workload(edge,JobDelays(((1,old),(write,read))),mask)
    runs = [simulate(args,opts,Capture(1,0,delay),2,PROGRAM,p)
            for p in ('split','bounded')]
    require(all(j['c']==MATRIX for j in runs),'bad replacement product')
    return runs


def timeline(job):
    edges = [t for t,r in enumerate(job['coupled']) if r[19]]
    actions = {t:r[0] for t,r in zip(edges,job['events'],strict=True)}
    names = {tag:op+str(tag) for _,tag,op,*_ in job['returns']}
    arrivals = dict(job['arrivals'])
    grants = {edges[r[0]]:r[1] for r in job['returns']}
    waiting = []
    rows = []
    for t in range(job['publication_clocks']):
        if t in arrivals:
            waiting.append(arrivals[t])
        passed = []
        if t in grants:
            tag = grants[t]
            passed = [names[w] for w in waiting[:waiting.index(tag)]]
            waiting.remove(tag)
        rows.append([names.get(arrivals.get(t),''),names.get(grants.get(t),''),
                     actions.get(t,'-'),passed])
    return rows


def sweep(cases):
    totals = Counter()
    for case in cases:
        a,b = replay(case)
        x,y = a['publication_clocks'],b['publication_clocks']
        overtakes = [r[3] for r in timeline(b) if r[3]]
        require(overtakes or a==b,'changed trace without bypass')
        totals['pairs'] += 1
        totals['ordered'] += x
        totals['bounded'] += y
        totals['changed'] += bool(overtakes)
        totals['bypass grants'] += len(overtakes)
        totals['writes passed'] += sum(map(len,overtakes))
        totals['earlier' if y<x else 'later' if y>x else 'tie'] += 1
    return dict(totals)


def panel(case,start,focus):
    jobs = replay(case)
    return dict(start=start,focus=focus-start,times=[j['publication_clocks'] for j in jobs],
                rows=[timeline(j)[start:start+16] for j in jobs])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    previous = product((35,36,40,44),('1','101','1001','10001','10000000001'),
                       (64,),(1,),(1,4,12,27,45),(12,48,96))
    # Concentrate on the reset boundary and sparse grants. Keep results separate.
    boundary = product(range(38,46),('10000','100000','1000000','10000000','100000000'),
                       (1,),(1,4,9,18),(1,2),(12,64))
    totals = [sweep(grid) for grid in (previous,boundary)]
    print(totals,flush=True)
    panels = [panel(FAST,84,87),panel(LIMIT,76,85),panel(SLOW,40,45)]
    data = 'const boundedReply = '+json.dumps(dict(totals=totals,panels=panels),
                                              separators=(',',':'))+';\n'
    path = ROOT/'examples'/'bounded_reply-data.js'
    if args.write:
        path.write_text(data)
    require(path.read_text()==data,'stale bounded comparison')
