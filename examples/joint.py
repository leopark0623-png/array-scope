"""Joint retry wait and cap optimization with a second calendar-based audit."""
from collections import defaultdict
from itertools import product
import sys

from cap_search import FULL, finish, targets
from disturbance import WAITS, MASKS, JOBS, DEADLINE, read, shift
from replay_repairs import load
from verify.retention import calendar


def calendar_table(caps,labels):
    """Derive all suffix lengths directly from independent service events."""
    durations = {}
    for r,w in product(range(6),range(2)):
        opts = shift(MASKS,(r,w,0))
        opts = opts[:4]+(3,)+opts[5:]
        clean = calendar(JOBS[2],0,2,*opts,caps=caps)[2]
        beats = [e for e in clean if read(e)]
        if [[e['target'],e['panel'],e['offset']] for e in beats]!=labels:
            raise ValueError('read order')
        for j in range(-1,len(beats)):
            trace = clean if j<0 else calendar(JOBS[2],0,2,*opts,caps=caps,
                                               deny=beats[j]['cycle'])[2]
            first = next(e['cycle'] for e in trace if e['phase']=='commit')
            for k in range(5):
                tick = first
                while MASKS[-1][(tick+k)%5]=='0':
                    tick += 1
                durations[r,w,k,j] = tick+1
                if finish(caps,0,r,w,k,j)!=tick+1:
                    raise ValueError((r,w,k,j,caps,'reservation mismatch'))
    return durations


def scenarios(cases):
    by_address = defaultdict(list)
    for addr,(start,r,w,k,j),before,clean in targets(cases):
        by_address[addr].append((start-WAITS[addr],r,w,k,j,before,clean))
    return by_address


def audit_scenarios(cases):
    # Independently assign each disturbed reset and logical ordinal. The
    # repeated observation must reconstruct the clean history on this workload.
    groups = defaultdict(list)
    for c in cases:
        r,w,k = c['key']
        accepted = {e[0] for e in c['events']}
        for event in [None,*c['events']]:
            tick,reset,base = (event[0],event[2],event[5]) if event else (-1,c['reset'],c['clocks'])
            remaining = accepted-{tick}
            history = sum(weight for t,weight in enumerate((4,2,1))
                          if t in remaining or t+6 in remaining)
            addr = 2*history+reset%2
            j = -1
            if event and event[6]==2:
                j = sum(e[6]==2 and e[0]<tick for e in c['events'])
            groups[addr].append((reset+1,r,w,k,j,base,event is None))
    return groups


def optimize(cases,audit=False):
    groups = scenarios(cases)
    if audit:
        if groups!=audit_scenarios(cases):
            raise ValueError('fault partition')
        labels = load('pressure','pressure')['labels']
    options = {0:defaultdict(list),1:defaultdict(list)}
    for caps in product(*(range(n+1) for n in FULL)):
        table = calendar_table(caps,labels) if audit else None
        def elapsed(t,r,w,k,j):
            if table is None:
                return finish(caps,t,r,w,k,j)
            return t+table[(r+t)%6,(w+t)%2,(k+t)%5,j]
        for addr,group in groups.items():
            for wait in range(31):
                if any(clean and elapsed(t+wait,r,w,k,j)>DEADLINE
                       for t,r,w,k,j,_,clean in group):
                    continue
                late = lost = total = 0
                for t,r,w,k,j,base,_ in group:
                    end = elapsed(t+wait,r,w,k,j)
                    late += end>DEADLINE
                    lost += base<=DEADLINE<end
                    total += end
                for cost in (0,1):
                    if cost<=wait<cost+30:
                        options[cost][addr].append((late,lost,total,wait,caps))
    result = {}
    for cost,rows in options.items():
        if rows.keys()!=groups.keys():
            raise ValueError('no feasible table')
        for protected in (False,True):
            def rank(x):
                return (x[1],x[0],*x[2:]) if protected else x
            result[cost,protected] = {a:min(v,key=rank) for a,v in rows.items()}
    return result


if __name__=='__main__':
    cases = load('disturbance','study')['cases']
    results = optimize(cases)
    if '--audit' in sys.argv:
        if optimize(cases,True)!=results:
            raise ValueError('different optimum')
        print('Independent calendar matched 432 x 60 x 18 durations and all winning rows')
    for (cost,protect),best in results.items():
        print('Minimum wait',cost,'protect',protect,'late / newly late',
              sum(x[0] for x in best.values()),sum(x[1] for x in best.values()))
