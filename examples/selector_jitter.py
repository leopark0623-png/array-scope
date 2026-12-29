"""Verify mixed lookup waits and decision padding against fixed-job C++ traces."""
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dag_plan import candidates, frontier, timed_frontier
from examples.dag_check import exhaustive
from examples.plan_check import PROFILES, observe, require

# Elapsed clocks for zero through three samples, indexed by the two waits.
SPANS = {'00': (0,1,2,3), '11': (0,1,3,5), '01': (0,1,2,4), '10': (0,1,3,4)}


def inspect(d,k,p,stats):
    phases = [replace(p,response=p.response[i:]+p.response[:i]) for i in range(len(p.response))]
    costs, streams = {}, []
    for i,q in enumerate(phases):
        # Equal total idle times give an independent control, regardless
        # of the division between samples, lookups and decision clocks.
        for t in range(8):
            for name in ('row','column'):
                seen = []
                costs[i,t,name[0].upper()] = observe(d,k,q,name,samples=t,
                                                     decision_delay=1,recorded=seen)
                stats['controls'] += 1
        streams.append(''.join(seen[:5]))

    def history(i,g):
        return ''.join(streams[i][t-1] for t in SPANS[g][1:])

    def search(variable,delay):
        histories, rows = [], []
        for g in SPANS if variable else ('00','11'):
            for i in range(len(phases)):
                histories.append(history(i,g))
                rows.append([[costs[i,n+delay-1,a][0] for a in 'RC'] for n in SPANS[g]])
        tables,count = exhaustive(histories,rows)
        choices = list(candidates(d,k,p,delay,gaps=(0,1),variable=variable))
        require(len(choices)==count,'incomplete search')
        stats['candidates'] += count
        return frontier(choices), tables[1]

    def optimize(variable,limit):
        trials, tables = [], []
        for delay in range(1,limit+1):
            plans, table = searches[variable,delay]
            trials.append((delay,plans))
            tables.append(table)
        merged = timed_frontier(trials)
        for cap in range(2,57):
            oracle = min(v for table in tables for b,v in table.items() if b<=cap)
            require(min(x.worst for x,r,_ in merged if r.size<=cap)==oracle,'wrong optimum')
        return merged[-1]

    def replay(plan,legacy=False):
        choice,rom,delay = plan
        runs = []
        for g,span in SPANS.items():
            for i,q in enumerate(phases):
                h = history(i,g)
                prefix,code = next((u,a) for u,a in choice.tree.terminals() if h.startswith(u))
                require(code!='!',f'rejected {d} {k} {q.response} {g} {prefix}')
                seen = []
                actual = observe(d,k,q,'row' if code=='R' else 'column',samples=len(prefix),
                                 recorded=seen,program=rom.bits,rom='dag',gap=tuple(map(int,g)),
                                 decision_delay=delay)
                stats['replays'] += 1
                require(''.join(seen)==prefix and actual==costs[i,span[len(prefix)]+delay-1,code],
                        'replay diverged from control')
                if actual[0]>choice.worst:
                    require(legacy and g in ('01','10'),'certified bound failed')
                    stats['late'] += 1
                runs.append([prefix,code,actual[0]])
        certified = runs[:2*len(phases)] if legacy else runs
        require(max(r[2] for r in certified)==choice.worst,'loose bound')
        return dict(bits=rom.bits,delay=delay,bound=choice.worst,runs=runs)

    searches = {(False,1): search(False,1)}
    for delay in range(1,4):
        searches[True,delay] = search(True,delay)
    old = replay(optimize(False,1),True)
    safe = replay(optimize(True,1))
    padded = replay(optimize(True,3))
    stats['groups'] += 1
    stats['tighter'] += padded['bound']<safe['bound']
    stats['smaller'] += len(padded['bits'])<len(safe['bits']) and padded['bound']==safe['bound']
    stats['penalty'] += safe['bound']>old['bound']
    return dict(d=d,k=k,mask=p.response,streams=streams,plans=[old,safe,padded])


def sweep():
    stats,cases = Counter(),[]
    for d,k,i in product(range(2,7),range(1,7),range(4)):
        cases.append(inspect(d,k,PROFILES[i],stats))
    return stats,cases


if __name__=='__main__':
    stats,cases = sweep()
    require(dict(stats)==dict(controls=7680,candidates=247560,replays=5760,groups=120,
                              tighter=9,smaller=19,penalty=1,late=1),'changed totals '+str(stats))
    print(dict(stats),flush=True)
    # Compact the offline artifact. R or C separates the prefix from the time.
    for case in cases:
        for plan in case['plans']:
            plan['runs'] = [h+a+str(t) for h,a,t in plan['runs']]
    page = ROOT/'selector-jitter.html'
    before,after = page.read_text().split('const cases=')
    generated = before+'const cases='+json.dumps(cases,separators=(',',':'))+';'+after.split(';',1)[1]
    if sys.argv[1:]==['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv)==1 and page.read_text()==generated,'stale jitter example')
