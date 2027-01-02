"""Charge setup and terminal work separately on identical matrix pairs."""
from collections import Counter
from pathlib import Path
from random import Random
import json
import sys

from batch_pair import capture
from decision_work import FULL, cost
from drain_sweep import PAUSES, workloads

PAGE = Path(__file__).resolve().parents[1]/'grant-reuse.html'
NAMES = ('Scan','Population','Fresh','Original','Grouped','Shuffled')


def run(pairs,pause,method,delay=0,limit=FULL):
    setup,logs = {},{}
    rows = capture(pairs,pause,delay,7,matrix=True,drain=True,
                   work=(dict.fromkeys(pairs,limit),method,logs),setup=setup)
    return rows,logs,setup


def break_even(scan,pop,fresh,build,warm):
    # The first call copies each key instead of comparing it. Both cost 2W.
    margin = min(scan,pop,fresh)-warm
    return build//margin+1 if margin>0 else 0


def experiment(delay=0,check=None):
    pairs = dict(workloads())
    keys = list(pairs)
    Random(312).shuffle(keys)
    grouped = dict(sorted(pairs.items(),key=lambda item:item[0][3:6]))
    shuffled = {k:pairs[k] for k in keys}
    totals = [[0]*5 for _ in NAMES]
    thresholds = Counter()
    samples = {}
    for pause in PAUSES:
        reference = capture(pairs,pause,delay,7,matrix=True,drain=True)
        if check:
            check(pairs,pause,delay,reference)
        costs = []
        for i,order in enumerate((pairs,pairs,pairs,pairs,grouped,shuffled)):
            rows,logs,setup = run(order,pause,min(i,3),delay)
            if rows!=reference:
                raise AssertionError(('schedule mismatch',pause,NAMES[i]))
            if i==2:
                fresh_logs = logs
            if i>=3 and logs!=fresh_logs:
                raise AssertionError(('cache changed trial',pause,NAMES[i]))
            series = {}
            for k,trace in logs.items():
                if any(t[3]<0 for t in trace):
                    raise AssertionError('incomplete forecast')
                compare,copy,build,dirty = setup[k]
                values = [cost(trace),compare,copy,build,bin(dirty).count('1')]
                for j,value in enumerate(values):
                    totals[i][j] += value
                series[k] = sum(values[:4])
            costs.append(series)
        for k in pairs:
            scan,pop,fresh = (s[k] for s in costs[:3])
            width = sum(map(len,k[3:6]))
            warm = cost(fresh_logs[k])+2*width
            build = fresh-cost(fresh_logs[k])
            n = break_even(scan,pop,fresh,build,warm)
            thresholds[n] += 1
            if n not in samples and fresh_logs[k]:
                samples[n] = [pause,k,scan,pop,fresh,build,warm]
    return dict(totals=totals,thresholds=sorted(thresholds.items()),
                examples=[samples[n] for n in sorted(samples)])


def sync(data,write=False):
    mark = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(mark)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+mark+payload+'</script>'+end,encoding='utf8')
    elif saved!=payload:
        raise AssertionError('stale reuse data')


if __name__=='__main__':
    result = [experiment(d) for d in (0,4)]
    for d,data in zip((0,4),result):
        print('delay',d,'search compare copy build rebuilds total')
        for name,row in zip(NAMES,data['totals']):
            print(name,*row,sum(row[:4]))
        print('strict crossover, zero means never',data['thresholds'])
    sync(result,'--write' in sys.argv)
