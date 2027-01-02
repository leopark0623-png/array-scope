"""Charge a resumable prefix and build optional next-grant tables on demand."""
from collections import Counter
import json
from pathlib import Path
import sys

from batch_pair import capture
from decision_work import FULL, cost
from drain_sweep import PAUSES, workloads
from lookahead import finish

PAGE = Path(__file__).resolve().parents[1]/'staged-grant.html'
POLICIES = (0,2,3)


def run(pairs,pause,channels,advance=0,limit=FULL,delay=0):
    report,logs = {},{}
    limits = dict.fromkeys(pairs,limit) if isinstance(limit,int) else limit
    rows = capture(pairs,pause,delay,7,matrix=True,drain=True,
                   work=(limits,channels,logs),setup=report,advance=advance)
    return rows,logs,report


def score(group,advance,cap):
    ahead = sum(min(width,advance)*n for width,n in group['widths'])
    for series in group['series']:
        inside = hits = saved = wins = 0
        for need,work,gain,n in series:
            decision = work-min(advance,need)
            inside += min(cap,decision)*n
            if decision>cap:
                hits += n
            else:
                saved += n*gain
                wins += n*int(gain>0)
        yield ahead,inside,ahead+inside,hits,wins,saved


def experiment(delay,validate=None,verify=False):
    pairs = dict(workloads())
    widths = Counter()
    bins = [Counter() for _ in POLICIES]
    for pause in PAUSES:
        fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
        ref = capture(pairs,pause,delay,7,matrix=True,drain=True)
        if validate:
            validate(pairs,pause,delay,ref)
        widths.update(sum(map(len,k[3:6])) for k in pairs)
        for channels,series in zip(POLICIES,bins):
            rows,logs,report = run(pairs,pause,channels,delay=delay)
            if rows!=ref:
                raise AssertionError('full calendar mismatch')
            if verify:
                limited,trials,usage = run(pairs,pause,channels,16,512,delay)
            for k,trace in logs.items():
                advanced,setup,mask,tables = report[k]
                if advanced or mask not in (0,3,7) or tables & ~mask or tables>>channels:
                    raise AssertionError(('unexpected coverage',k,report[k]))
                if any(r<0 for t,p,e,r in trace):
                    raise AssertionError('unexpected cutoff')
                # In this suite any attempted publication touches input and
                # store first. Only the trailing reader count can be skipped.
                sizes = list(map(len,k[3:6]))
                need = sum(w for i,w in enumerate(sizes) if mask & (1<<i))
                expected = need+2*sum(w for i,w in enumerate(sizes) if tables & (1<<i))
                if expected!=setup:
                    raise AssertionError(('setup traffic',k,setup,expected))
                gain = finish(fixed[k])-finish(ref[k])
                if gain<0:
                    raise AssertionError('finish regression')
                series[need,cost(trace),gain] += 1
                if verify:
                    decision = cost(trace)-min(16,need)
                    cutoff = decision>512
                    if limited[k]!=(fixed[k] if cutoff else ref[k]):
                        raise AssertionError(('budget calendar',k))
                    if usage[k][0]!=min(16,sum(sizes)) or cost(trials[k])!=min(512,decision):
                        raise AssertionError(('budget traffic',k))
                    if any(r<0 for t,p,e,r in trials[k])!=cutoff:
                        raise AssertionError(('cutoff',k))
    return dict(widths=sorted(widths.items()),
                series=[[[*key,n] for key,n in sorted(b.items())] for b in bins])


def sync(data,write=False):
    mark = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(mark)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+mark+payload+'</script>'+end,encoding='utf8')
    elif payload!=saved:
        raise AssertionError('stale staged data')


if __name__=='__main__':
    data = []
    for d in (0,4):
        group = experiment(d)
        data.append(group)
        print('delay advance cap channels ahead inside total cutoffs wins saved')
        for a in (0,16,64):
            for cap in (512,FULL):
                for policy,row in zip(POLICIES,score(group,a,cap)):
                    print(d,a,cap,policy,*row,flush=True)
    sync(data,'--write' in sys.argv)
