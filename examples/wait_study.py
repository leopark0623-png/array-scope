"""Check the budget frontier against exhaustive compiled simulation."""
import csv
from itertools import product
import io
import json
import subprocess

from bounds import Scheduler, bound, suffix


def outputs(binary, stimulus):
    job = stimulus(1,3,4)
    yield '1x3x4.txt', job
    model = Scheduler(1,3,4,size=1,bandwidth=4,stage=3)
    cmd = [binary.parent/'waits']
    counts = list(map(int,subprocess.check_output(cmd,input='1 3 4 1 2 4 3 0 3 1\n',
                                                  text=True).split()))
    bins = [[] for _ in range(20)]
    for waits,cycles in zip(product(*([range(4)]*5+[range(2)]*4)),counts,strict=True):
        bins[sum(waits)].append(cycles)
    data = io.StringIO()
    out = csv.writer(data,lineterminator='\n')
    out.writerow(['blocked','scripts','min_clocks','max_clocks','at_max','reads','writes'])
    witnesses = []
    for b,values in enumerate(bins):
        result = bound(model,range(4),3,1,b)
        reads,writes = suffix(result).splitlines()
        if result['maximum'] != max(values):
            raise ValueError('incorrect maximum')
        replay = job+suffix(result)
        run = json.loads(subprocess.check_output(
            [binary,'--resume','1','--delays','1','--size','1','--stage','3','--bandwidth','4'],
            input=replay,text=True))
        if run['stats']['cycles'] != max(values) or run['stats']['blocked'] != b:
            raise ValueError('incorrect witness')
        if b == 13:
            yield 'wait-13.txt', replay
        witnesses.append((reads+writes).replace(' ',''))
        out.writerow([b,len(values),min(values),max(values),values.count(max(values)),reads,writes])
    yield 'waits.csv',data.getvalue()
    # One hexadecimal digit for each of 16,384 runs relative to the fastest.
    minimum = min(counts)
    payload = dict(base=minimum,latency=''.join(format(t-minimum,'x') for t in counts),
                   witnesses=witnesses)
    yield 'waits.js','const sweep = '+json.dumps(payload,separators=(',',':'))+';\n'
