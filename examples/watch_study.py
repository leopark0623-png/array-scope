"""Compare time to publication and time to an empty memory port."""
import argparse
import csv
from collections import Counter
from io import StringIO
from itertools import islice, product
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.edges import require
from verify.watch import Case, check


def panel():
    for d, mask, first, gap in product((2,3,8,16,32,64), range(1,32), range(3,8), range(1,10)):
        for n in range(1,5):
            yield Case(n,d,format(mask,'05b'),first,first+gap)


def capture(binary, cases):
    pending = iter(cases)
    while batch := list(islice(pending, 256)):
        raw = subprocess.check_output([binary.with_name('watch')],
            input=''.join(c.line() for c in batch), text=True, timeout=30)
        lines = iter(raw.splitlines())
        for case in batch:
            group = []
            for line in lines:
                group.append(line)
                if line.startswith('end ') or line in ('impossible','unproven'):
                    break
            quiet = check(case, group)
            commit = None if group[-1] in ('impossible','unproven') else int(group[-1].split()[1])
            yield case, commit, quiet, group
        require(next(lines,None) is None, 'extra frames')


def table(header, rows):
    f = StringIO()
    writer = csv.writer(f, lineterminator='\n')
    writer.writerow(header.split())
    writer.writerows(rows)
    return f.getvalue()


def diagram(witnesses):
    """Elapsed clocks are lengths. A mark at the right edge denotes publication."""
    navy, muted, teal, gold = '#102d46', '#436076', '#087b78', '#f3b754'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 615" role="img">',
           '<title>Two tag-count comparisons under return backpressure</title>',
           '<rect width="1000" height="615" fill="#edf3f6"/>']

    def label(x,y,s,size=17,color=navy,bold=False):
        weight = 700 if bold else 400
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="DejaVu Sans,sans-serif" '
                   f'font-weight="{weight}" font-size="{size}">{s}</text>')

    def rect(x,y,w,h,color):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')

    label(36,38,'ARRAYSCOPE    /    MEMORY RETURNS',15,teal,True)
    label(36,82,'When do extra tags help?',35,navy,True)
    rect(38,107,22,16,teal)
    label(70,122,'Clocks to publish')
    rect(285,107,22,16,gold)
    label(317,122,'Additional clocks to drain')
    label(735,122,'READY repeats 00001',16,muted)
    for k,(delay,a,b,caption) in enumerate([
            (8,6,15,'A second tag lets a cancelled job consume service slots.'),
            (64,5,6,'A third tag avoids reuse while two old replies are pending.')]):
        y = 146+214*k
        rect(26,y,948,200,'white')
        label(47,y+34,caption,21,navy,True)
        label(47,y+62,f'Resets at {a} and {b}   /   Reads issued at 3 and 4 are due at {3+delay}',16,muted)
        for tick in range(0,101,20):
            x = 155+tick*7
            rect(x,y+78,1,93,'#cad9df')
            label(x-5,y+189,tick,14,muted)
        for j,n in enumerate((1+k,2+k)):
            pub,total = witnesses[n,delay,a,b]
            top = y+88+j*43
            label(47,top+20,f'{n} tag'+('s' if n>1 else ''),18,navy,True)
            rect(155,top,7*pub,28,teal)
            label(155+7*pub-38,top+20,pub,17,'white',True)
            if total > pub:
                rect(155+7*pub,top,7*(total-pub),28,gold)
                label(168+7*pub,top+20,f'+{total-pub} to drain',17,navy,True)
            label(170+7*total,top+20,f'{total} total',16,navy,True)
    label(37,597,'Synthetic INT8 dot products   /   Two read slots per tag   /   C++ simulation checked against Python',16,muted)
    return '\n'.join(svg+['</svg>',''])


def outputs(binary):
    totals = {n: Counter() for n in range(1,5)}
    witnesses = {}
    extrema = {}
    for case, commit, quiet, group in capture(binary, panel()):
        n = case.tags
        c = totals[n]
        c['runs'] += 1
        c['commit'] += commit
        c['quiet'] += quiet
        c['tail'] += quiet > commit
        c['max_tail'] = max(c['max_tail'], quiet-commit)
        if case.mask == '00001' and (case.delay,case.first,case.second) in ((8,6,15),(64,5,6)):
            witnesses[n,case.delay,case.first,case.second] = commit,quiet
        events = []
        held = False
        overlap = interrupted = False
        for row in group:
            kind = row.split()[0]
            if kind in ('tick','tail','reset'):
                if kind == 'tail' and 'drop' in events:
                    c['tail_drops'] += 1
                interrupted |= kind == 'reset' and held
                if kind != 'reset':
                    held = 'hold' in events or 'old' in events
                overlap |= 'issue' in events and ('old' in events or 'drop' in events)
                events.clear()
            else:
                events.append(kind)
        c['reset_hold'] += interrupted
        c['overlap'] += overlap
        if n == 1:
            results = []
        results += [commit,quiet]
        if n == 4:
            require(results[4:6] == results[6:8], 'unexpected fourth tag effect')
            args = case.line().split()[1:]
            for a,b in ((1,2),(2,3),(1,3)):
                for j,metric in enumerate(('publish','quiet')):
                    delta = results[2*a-2+j]-results[2*b-2+j]
                    key = (a,b,metric)
                    stat = extrema.setdefault(key,Counter())
                    stat['faster' if delta>0 else 'slower' if delta<0 else 'equal'] += 1
                    for name,sign in [('best',1),('worst',-1)]:
                        if name not in stat or sign*delta > sign*stat[name]:
                            stat[name] = delta
                            stat[name+'_case'] = ' '.join(args)
    yield 'watch.svg', diagram(witnesses)
    fields = 'runs commit quiet tail max_tail tail_drops reset_hold overlap'
    yield 'watch_totals.csv', table('tags slots '+fields,
        ([n,2*n]+[c[k] for k in fields.split()] for n,c in totals.items()))
    fields = 'faster equal slower best best_case worst worst_case'
    yield 'watch_comparison.csv', table('from to metric '+fields,
        (list(key)+[c[k] for k in fields.split()] for key,c in extrema.items()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for name, data in outputs(ROOT/'build/arrayscope'):
        path = ROOT/'examples'/name
        if args.check:
            require(data.encode() == path.read_bytes(), name+' differs')
            print('Verified',name)
        else:
            path.write_text(data)
