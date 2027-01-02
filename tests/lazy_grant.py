"""Measure setup inside or outside the same terminal decision limit."""
from collections import Counter
import json
from pathlib import Path
import sys

from batch_pair import capture
from decision_work import FULL, check_prefix, cost, score
from drain_sweep import PAUSES, workloads
from lookahead import finish

PAGE = Path(__file__).resolve().parents[1]/'lazy-grant.html'


def run(pairs,pause,kind,delay=0,limit=FULL,lazy=True):
    setup,logs = {},{}
    limits = dict.fromkeys(pairs,limit) if isinstance(limit,int) else limit
    rows = capture(pairs,pause,delay,7,matrix=True,drain=True,
                   work=(limits,kind,logs),setup=setup,lazy=lazy)
    return rows,logs,setup


def experiment(delay,validate=None,verify=False):
    pairs = dict(workloads())
    results = []
    for pause in PAUSES:
        fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
        ref = capture(pairs,pause,delay,7,matrix=True,drain=True)
        if validate:
            validate(pairs,pause,delay,ref)
        for i,(kind,lazy) in enumerate(((1,False),(1,True),(2,False),(2,True))):
            if not pause:
                results.append(dict(outside=0,setup=0,channels=[0,0,0],bins=Counter()))
            result = results[i]
            rows,logs,setup = run(pairs,pause,kind,delay,lazy=lazy)
            if rows!=ref:
                raise AssertionError('unlimited schedule changed')
            if not lazy:
                eager = logs
            for k,trace in logs.items():
                compare,copy,build,mask = setup[k]
                if compare or copy or any(t[-1]<0 for t in trace):
                    raise AssertionError(('incomplete or shared',k))
                if lazy:
                    if [(t,e,r) for t,p,e,r in trace]!=[(t,e,r) for t,p,e,r in eager[k]]:
                        raise AssertionError(('trial sequence',k))
                    if cost(trace)!=cost(eager[k])+build:
                        raise AssertionError(('setup accounting',k))
                else:
                    result['outside'] += build
                    mask = 7  # All B1 shapes in this suite fit one tile.
                for ch in range(3):
                    result['channels'][ch] += (mask>>ch)&1
                result['setup'] += build
                gain = finish(fixed[k])-finish(rows[k])
                if gain<0:
                    raise AssertionError(('finish regression',k))
                result['bins'][cost(trace),gain] += 1
            if verify:
                limited = run(pairs,pause,kind,delay,512,lazy)
                check_prefix(fixed,(rows,logs),limited[:2],dict.fromkeys(pairs,512))
                for k,(_,_,spent,ready) in limited[2].items():
                    if spent>setup[k][2] or ready & ~setup[k][3]:
                        raise AssertionError(('setup prefix',k))
                    if cost(logs[k])<=512 and limited[2][k]!=setup[k]:
                        raise AssertionError(('completed setup',k))
    for result in results:
        result['bins'] = [[n,g,c] for (n,g),c in sorted(result['bins'].items())]
    return results


def sync(data,write=False):
    mark = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(mark)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+mark+payload+'</script>'+end,encoding='utf8')
    elif payload!=saved:
        raise AssertionError('stale first-use data')


if __name__=='__main__':
    data = [experiment(d) for d in (0,4)]
    for delay,group in zip((0,4),data):
        for row in group:
            print('delay',delay,'setup',row['setup'],'channels',row['channels'])
            for cap in (0,512,FULL):
                hits,wins,saved,spent = score(row,cap)
                print(cap,hits,wins,saved,spent+row['outside'])
            print('peak',max(n for n,g,c in row['bins']),'last gain',
                  max(n for n,g,c in row['bins'] if g))
    sync(data,'--write' in sys.argv)
