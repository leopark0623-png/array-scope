"""Matched, fixed-window experiments on the two-tag return bus."""
import argparse
import json
from collections import Counter
from itertools import groupby
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.watch_study import Case, capture, panel, table
from verify.edges import require

POLICIES = ('cyclic','pool')
MODES = [(p,b,e) for p in POLICIES for e in (0,1) for b in range(4)]


def stimuli():
    for c in panel():
        if c.tags == 2:
            for p,b,e in MODES:
                yield Case(2,c.delay,c.mask,c.first,c.second,p,'double',16,b,e)


def key(run):
    c = run[0]
    return c.delay, c.mask, c.first, c.second


def study(binary):
    totals = {mode:Counter() for mode in MODES}
    pairs = {}
    for identity, group in groupby(capture(binary,stimuli()),key):
        runs = {}
        for c,t,q,g in group:
            mode = c.policy,c.bits,c.echo_delay
            require(mode not in runs,'duplicate run')
            counts = Counter(g)
            require(sum(line.startswith('discard ') for line in g)==c.echo_delay,
                    'wrong number of copies')
            runs[mode] = t
            totals[mode].update(jobs=1,publish=t,drain=q,credit=counts['wait credit'],
                                address=counts['wait address'],reuse=counts['wait reuse'])
        require(runs.keys()==totals.keys(),'incomplete group')
        for p,b,e in MODES:
            targets = []
            if p=='cyclic':
                targets.append(('pool',b,e))
            if b<3:
                targets.append((p,b+1,e))
            if not e:
                targets.append((p,b,1))
            for dest in targets:
                delta = runs[p,b,e]-runs[dest]
                stats = pairs.setdefault((p,b,e)+dest, Counter())
                stats['win' if delta>0 else 'loss' if delta<0 else 'tie'] += 1
                for sign,name in ((1,'best'),(-1,'worst')):
                    if name not in stats or sign*delta>sign*stats[name]:
                        stats[name] = delta
                        stats[name+'_case'] = ' '.join(map(str,identity))
    require(all(s['jobs']==8370 for s in totals.values()),'panel size')
    return totals,pairs


# Each view varies only the sequence width. Keep the raw ordered events
# for every clock, including turns with no return traffic.
VIEWS = [
    ('Wrap under pressure',16,'00011',0,9,2,2,1,15,
     'At clock 15 the old copy arrives on its deadline. With one bit, the new read gets the same identity on that edge. Follow the held copy to 18 and the fresh operands to 23.'),
    ('The extra read',16,'11000',7,16,16,1,1,15,
     'With two bits, one more read escapes just before reset 16. It returns at 21 and shifts another cancelled reply to 25. The final useful transfer moves from 31 to 35.'),
    ('Earlier result',32,'11110',6,11,16,1,2,17,
     'Three bits let the last read issue at 17. Two bits must wait for sequence 0 until 28. Both ports still drain at 41.'),
    ('Two resets',2,'00010',5,6,1,1,0,4,
     'A held duplicate first appears at 4, survives resets 5 and 6, then drains at 8. With zero bits the same slot was already reserved again at 4.'),
    ('No free address',64,'00001',5,10,16,1,0,9,
     'One bit permits an extra read at 9. After reset 10 all four slots are waiting on cancelled reads. No address is available until 69.')
]


def viewer(binary):
    views = []
    for title,d,m,a,z,bound,lag,start,focus,note in VIEWS:
        jobs = [Case(2,d,m,a,z,'pool','double',bound,b,lag) for b in (start,start+1)]
        runs = []
        for c,t,q,lines in capture(binary,jobs):
            edges,events = [],[]
            for line in lines[:-1]:
                if line.startswith(('reset ','tick ','tail ')):
                    if line.startswith('reset '):
                        events.append('reset')
                    edges.append(events)
                    events = []
                else:
                    events.append(line)
            require(len(edges)==q and not events,'incomplete viewer trace')
            runs.append(dict(bits=c.bits,commit=t,edges=edges,command=c.line().strip()))
        views.append(dict(title=title,focus=focus,note=note,runs=runs))
    source = (ROOT/'examples/pool_guard.template').read_text()
    return source.replace('@DATA@',json.dumps(views,separators=(',',':')))


def outputs(binary):
    yield '../pool_guard.html',viewer(binary)
    totals,pairs = study(binary)
    fields = 'jobs publish drain credit address reuse'
    yield 'pool_guard.csv',table('policy bits echo histories '+fields,
        ([p,b,e,4<<b]+[s[k] for k in fields.split()] for (p,b,e),s in totals.items()))
    fields = 'win tie loss best best_case worst worst_case'
    yield 'pool_guard_pairs.csv',table('from bits echo to new_bits new_echo '+fields,
        (list(pair)+[s[k] for k in fields.split()] for pair,s in pairs.items()))


if __name__ == '__main__':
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
