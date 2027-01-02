"""Compare terminal search costs on the existing paired matrix fixtures."""
from collections import Counter
import json
from pathlib import Path
import sys

from batch_pair import capture
from drain_sweep import PAUSES, workloads
from lookahead import finish

PAGE = Path(__file__).resolve().parents[1]/'decision-work.html'
FULL = 1000000


def measure(pairs,pause,indexed,limit=FULL,delay=0):
    logs = {}
    limits = dict.fromkeys(pairs,limit) if isinstance(limit,int) else limit
    rows = capture(pairs,pause,delay,7,matrix=True,drain=True,work=(limits,indexed,logs))
    return rows,logs


def cost(log):
    return sum(p+e for _,p,e,_ in log)


def check_prefix(base,full,limited,limits):
    expected,original = full
    actual,logs = limited
    for k,trace in logs.items():
        budget = limits[k]
        expired = cost(original[k])>budget
        if actual[k]!=(base[k] if expired else expected[k]):
            raise AssertionError(('different transfer schedule',k,budget,original[k],trace))
        if not expired:
            if trace!=original[k]:
                raise AssertionError(('changed accounting',k))
            continue
        if not trace or trace[-1][3]!=-1 or cost(trace)!=budget:
            raise AssertionError(('wrong cutoff',k,trace,budget))
        i = len(trace)-1
        if trace[:i]!=original[k][:i]:
            raise AssertionError(('lost trial',k))
        t,p,e,_ = trace[-1]
        clock,probes,events,_ = original[k][i]
        if t!=clock or p>probes or e>events or p+e>=probes+events:
            raise AssertionError(('invalid partial trial',k))


def histogram(base,trial):
    rows,logs = trial
    bins = Counter()
    probes,events,rejected,accepted = 0,0,0,0
    for k,trace in logs.items():
        a,b = rows[k]
        fixed = base[k][1]
        if b[2]>fixed[2] or b[3]>fixed[3]:
            raise AssertionError(('deadline',k))
        for j,(clock,p,e,ok) in enumerate(trace):
            if p<1 or e<0 or ok!=int(clock==a[2]) or clock!=trace[0][0]+j:
                raise AssertionError(('trial',k,trace))
            probes += p
            events += e
            if ok:
                accepted += p+e
            else:
                rejected += p+e
        gain = finish(base[k])-finish(rows[k])
        bins[cost(trace),gain] += 1
    return dict(probes=probes,events=events,rejected=rejected,accepted=accepted,
                bins=[[n,g,hits] for (n,g),hits in sorted(bins.items())])


def score(data,budget):
    hits,wins,saved,spent = 0,0,0,0
    for n,g,count in data['bins']:
        spent += min(n,budget)*count
        if n>budget:
            hits += count
        elif g:
            saved += count*g
            wins += count
    return hits,wins,saved,spent


def experiment(delay=0,verify=False):
    pairs = dict(workloads())
    groups = []
    for pause in PAUSES:
        base = capture(pairs,pause,-1,3,matrix=True,drain=True)
        reference = capture(pairs,pause,delay,7,matrix=True,drain=True)
        metrics = []
        for indexed in (False,True):
            full = measure(pairs,pause,indexed,delay=delay)
            if full[0]!=reference:
                raise AssertionError('unlimited schedule changed')
            result = histogram(base,full)
            metrics.append(result)
            if verify:
                limits = dict.fromkeys(pairs,512)
                limited = measure(pairs,pause,indexed,limits,delay)
                check_prefix(base,full,limited,limits)
                if sum(cost(trace) for trace in limited[1].values())!=score(result,512)[3]:
                    raise AssertionError('budget accounting')
        if metrics[0]['events']!=metrics[1]['events']:
            raise AssertionError('event mismatch')
        groups.append(metrics)
    return groups


def sync(data,write=False):
    mark = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(mark)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+mark+payload+'</script>'+end,encoding='utf8')
    elif payload!=saved:
        raise AssertionError('stale decision work data')


if __name__=='__main__':
    delay = 4 if '--delay4' in sys.argv else 0
    groups = experiment(delay,verify=True)
    for name,series in zip(('scan','index'),zip(*groups)):
        print(name,'delay',delay,'probes events rejected_work accepted_work peak')
        print(*(sum(s[k] for s in series) for k in ('probes','events','rejected','accepted')),
              max(n for s in series for n,g,c in s['bins']))
        print('cap fallbacks wins saved spent')
        for cap in (0,64,128,256,512,1024,2048,4096,FULL):
            print(cap,*map(sum,zip(*(score(s,cap) for s in series))))
    if not delay:
        sync(groups,'--write' in sys.argv)
