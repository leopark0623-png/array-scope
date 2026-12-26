"""Separate read credits from write acknowledgements without adding a return lane."""
import argparse
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.spill_arrivals import workload, DEFAULT
from verify.coupled import BINARY, Capture
from verify.diagnose import require
from verify.posted import JobDelays
from verify.spill_arrivals import simulate

PROGRAM = Path(os.environ.get('COUPLED_BINARY',BINARY))
POLICIES = (('strict',1),('split',1),('split',2),('strict',4))
MATRIX = [-96,39,-54,-14,-54,39,-96,35]


def replay(edge=35,mask='1001',delay=12,latency=12):
    if edge is None:
        args,opts = workload()
        cfg = DEFAULT
    else:
        args,opts = workload(edge,JobDelays(((1,64),(1,delay))),mask)
        cfg = Capture(1,0,latency)
    runs = [simulate(args,opts,cfg,n,PROGRAM,p) for p,n in POLICIES]
    require(all(j['c']==MATRIX for j in runs),'wrong product')
    # A blocking reader plus one reset can have at most two reads in flight.
    require({k:v for k,v in runs[2].items() if k!='reply_state'}==runs[3],
            'unexpected divergence with two read credits')
    return runs


def collisions(job):
    """Count grants which retire an ACK while a read is already waiting."""
    edges = [t for t,row in enumerate(job['coupled']) if row[19]]
    return [edges[r[0]] for r in job['returns'] if r[2]=='W' and
            edges[r[0]]>0 and job['reply_state'][edges[r[0]]-1][1]]


def sweep():
    totals = Counter()
    for params in product((35,36,40,44),('1','101','1001','10001','10000000001'),
                          (1,4,12,27,45),(12,48,96)):
        runs = replay(*params)
        times = [j['publication_clocks'] for j in runs]
        for name,t in zip(('shared1','split1','split2','shared4'),times):
            totals[name] += t
        for key,x,y in [('split vs shared',times[1],times[0]),
                        ('two vs one',times[2],times[1])]:
            totals[key+(' earlier' if x<y else ' later' if x>y else ' tie')] += 1
        totals['pairs'] += 1
        totals['two waiting'] += any(row[1]==2 for row in runs[2]['reply_state'])
        totals['ack ahead'] += bool(collisions(runs[2]))
        totals['blocked grants'] += len(collisions(runs[2]))
        totals['elapsed'] += sum(times)
    return dict(totals)


def panel(params,start,stop):
    runs = replay(*params)
    job = runs[2]
    edges = [t for t,row in enumerate(job['coupled']) if row[19]]
    kinds = {r[1]:r[2]+str(r[1])+('*' if r[4] else '') for r in job['returns']}
    arrivals = {t:kinds[tag] for t,tag in job['arrivals']}
    retires = {edges[r[0]]:kinds[r[1]] for r in job['returns']}
    return dict(start=start,times=[j['publication_clocks'] for j in runs],
                rows=[[arrivals.get(t,''),*job['reply_state'][t],retires.get(t,'')]
                      for t in range(start,stop)])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    totals = sweep()
    print(totals,flush=True)
    panels = [panel((),94,104),panel((35,'10000000001',1),83,101),
              panel((None,),56,74),panel((35,'101',1),69,85)]
    data = 'const splitReply = '+json.dumps(dict(totals=totals,panels=panels),
                                            separators=(',',':'))+';\n'
    path = ROOT/'examples'/'split_reply-data.js'
    if args.write:
        path.write_text(data)
    require(path.read_text()==data,'outdated reply comparison')
