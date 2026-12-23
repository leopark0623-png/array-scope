"""Distinguish infeasible two-source inputs from avoidable deadline misses."""
import argparse
import json
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.watch_study import Case, capture, panel, table
from verify.edges import require
from verify.pair import schedules

# Bound, A delay, B delay. Both copies are armed after transfer B.
MODES = [(6,1,1),(6,5,1),(6,6,1),(6,1,5),(6,6,6),(12,11,1)]


def jobs():
    for c in panel():
        if c.tags==2:
            for bound,x,y in MODES:
                yield Case(2,c.delay,c.mask,c.first,c.second,'pool','double',bound,1,x,y)


def sources(lines):
    clock = 0
    stamps = []
    for line in lines:
        if line.startswith(('take ','drop ')):
            stamps.append(clock)
            if len(stamps)==2:
                return tuple(stamps)
        clock += line.startswith(('tick ','reset ','tail '))
    raise ValueError('missing originals')


def classify(case,lines):
    a,b = sources(lines)
    orders = {x<y for x,y in schedules(case,a,b)}
    if not orders:
        return 'impossible'
    if len(orders)==2:
        return 'either'
    return 'only_A' if True in orders else 'only_B'


def totals(binary):
    counts = {mode:Counter() for mode in MODES}
    for c,t,q,g in capture(binary,jobs()):
        group = counts[c.lifetime,c.echo_delay,c.second_delay]
        order = classify(c,g)
        group[order] += 1
        require((order=='impossible')==(t is None),'feasibility mismatch')
        if t is not None:
            require(sum(l.startswith('discard ') for l in g)==2,'copy count')
            a,b = sources(g)
            greedy = 'only_A' if a+c.echo_delay<=b+c.second_delay else 'only_B'
            group.update(completed=1,clocks=q,publish=t,
                         rescued=int(order not in (greedy,'either')))
    return counts


def viewer(binary):
    # Source payloads are distinct. Extract first and last copy edges
    # from the checked C++ bus instead of simulating service in the UI.
    cases = (Case(2,2,'00001',5,z,'pool','double',k,1,x,1)
             for z in range(10,17) for k in range(6,13) for x in range(1,k+1))
    records = {}
    for c,t,q,g in capture(binary,cases):
        require(sources(g)==(4,9),'unexpected prefix')
        allowed = list(schedules(c,4,9))
        turns = {}
        clock = 0
        for line in g:
            if line.startswith(('hold-copy ','discard ')):
                label = {'-128':'A','-91':'B'}[line.split()[5]]
                turns.setdefault(label,[clock,clock])[1] = clock
            clock += line.startswith(('tick ','reset ','tail '))
        require(bool(allowed)==(t is not None),'unexpected feasibility')
        if allowed:
            require((turns['A'][0],turns['B'][0]) in allowed,'bad actual schedule')
        records[f'{c.second}-{c.lifetime}-{c.echo_delay}'] = [allowed,turns,t]
    require(len(records)==441,'missing captures')
    template = (ROOT/'examples/pair.template').read_text()
    return template.replace('@DATA@',json.dumps(records,separators=(',',':')))


def outputs(binary):
    yield '../pair.html',viewer(binary)
    counts = totals(binary)
    fields = 'completed impossible only_A only_B either rescued publish clocks'
    for s in counts.values():
        require(s['completed']+s['impossible']==8370,'incomplete study')
    yield 'pair.csv',table('lifetime lag_A lag_B '+fields,
        (list(mode)+[s[k] for k in fields.split()] for mode,s in counts.items()))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    for name,data in outputs(ROOT/'build/watch'):
        path = ROOT/'examples'/name
        if args.check:
            require(path.read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            path.write_text(data)
