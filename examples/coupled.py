"""Compare placement of a fixed trace storage budget in a live split-K run."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.payload import control,experiment
from verify.coupled import BINARY,Capture,measure
from verify.diagnose import require
from verify.trace_reader import delivery

SHAPES = ((1,1,1,1),(2,3,2,1),(3,7,2,3),(2,4,1,1),
          (1,4,4,2),(2,2,2,2),(3,3,3,3),(3,7,2,3))
LAYOUTS = ((1,0),(1,1),(2,0),(2,1),(3,0),(8,0))
MASKS = ('1','1111000','1'*16+'0'*12)
RESETS = ((),(6,),(12,),(18,),(27,),(35,),(48,),(52,53),(60,),(90,))


def workload(shapes=SHAPES):
    args,opts = experiment(shapes,tuple(6+7*i for i in range(len(shapes)-1)),tags=(2,4,1))
    baseline,_ = control(args,opts)
    return args,opts,baseline


def metrics(job):
    trace = job['coupled']
    return [job['publication_clocks'],delivery(trace),len(trace)]


def sweep(binary):
    source = workload()
    require(source[2]['cycles']==92 and source[2]['c']==[29,71,111,-81,-45,-12],'baseline')
    stats = Counter()
    cases = []
    for first,retry,ready,resets in product((4,8,12,17,23),(1,24),MASKS,RESETS):
        results = []
        for cap,stage in LAYOUTS:
            cfg = Capture(cap,stage,first,retry,ready,resets)
            job = measure(*source,cfg,binary)
            summary = metrics(job)
            results.append(summary)
            stats['edges'] += summary[2]
            stats['runs'] += 1
            stats['tail'] += summary[2]>summary[0]
            stats[f'{cap}+{stage}'] += summary[0]
        for j in (1,3):
            a,b = results[j][0],results[j+1][0]
            stats[f'{sum(LAYOUTS[j])} words '+('stage' if a<b else 'ring' if a>b else 'tie')] += 1
        cases.append([first,retry,ready,list(resets),results])
    print(dict(stats))
    return cases


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary',type=Path,default=BINARY)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    cases = sweep(args.binary)
    file = ROOT/'examples'/'coupled-data.js'
    data = 'const coupledData = [\n'+',\n'.join(json.dumps(r,separators=(',',':')) for r in cases)+'\n];\n'
    if args.write:
        file.write_text(data)
    require(file.read_text()==data,'stale coupled data')
