"""Paired comparisons and compact, checked transcripts for the allocation viewer."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import groupby
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.watch_study import panel, capture, table
from verify.edges import require
from verify.watch import Case

MODES = (('cyclic',2), ('whole',2), ('pool',2), ('cyclic',3))
NAMES = ('wrap','whole','pool','three')
WITNESSES = [
    ('One free slot', 64, '00001', 5, 9, 'double', 12,
     'Three old reads occupy three addresses. Pool issues into the remaining slot at clock 12. Whole waits for a fully free tag.'),
    ('All four busy', 64, '00001', 5, 10, 'double', 13,
     'Move the second reset one clock later. A fourth old request takes the last slot. Only the six-slot design can issue at clock 13.'),
    ('Early wins', 64, '11001', 4, 5, 'single', 8,
     'Pool can issue at clock 8 while Wrap waits for tag 0. Compare the same clock in Early loses.'),
    ('Early loses', 64, '11001', 4, 5, 'double', 8,
     'The history through clock 7 is identical to Early wins. Here the read at 8 hits a second slow window. Wrap misses that window.'),
    ('Worst loss', 64, '10000', 3, 5, 'double', 10,
     'Wrap starts at 10 as the stale reply transfers. Pool already issued at 8 and 9. Those two reads cannot return before clock 72.'),
    ('Same-tag reuse', 16, '11100', 4, 11, 'single', 15,
     'Pool drops the old reply at address 0.0 and reuses that address on the same edge. Slot 0.1 still holds an old request.'),
]


def cases():
    for c in panel():
        if c.tags == 2:
            for pattern in ('single','double'):
                for policy,n in MODES:
                    yield replace(c,tags=n,policy=policy,pattern=pattern)


def frames(lines):
    """Keep operation and address only after full payload verification."""
    trace, edge = [], []
    for line in lines:
        kind,*fields = line.split()
        if kind in ('tick','tail','reset'):
            require(int(fields[0]) == len(trace), 'clock discontinuity')
            trace.append(['reset'] if kind == 'reset' else edge)
            edge = []
        elif kind != 'end':
            edge.append(kind+' '+fields[0]+'.'+fields[1])
    return trace


def study(binary):
    totals = Counter()
    stats = {}
    demos = {(d,m,a,b,k):[] for _,d,m,a,b,k,_,_ in WITNESSES}
    flips = 0
    def key(row):
        c = row[0]
        return c.delay,c.mask,c.first,c.second,c.pattern
    for group, data in groupby(capture(binary,cases()),key):
        *args, pattern = group
        runs = list(data)
        require(tuple((c.policy,c.tags) for c,*_ in runs)==MODES,'policy order')
        signature = ' '.join(map(str,args))
        if group in demos:
            demos[group] = [dict(commit=t,edges=frames(lines)) for _,t,_,lines in runs]
        for i,(_,pub,quiet,_) in enumerate(runs):
            totals[pattern,i,'jobs'] += 1
            totals[pattern,i,'publish'] += pub
            totals[pattern,i,'drain'] += quiet
        saving = runs[0][1]-runs[2][1]
        if pattern == 'single':
            base = signature,saving
        else:
            require(base[0] == signature,'unpaired workload')
            flips += base[1]>0 and saving<0
        for a,b in ((0,1),(0,2),(1,2),(2,3)):
            for j,metric in enumerate(('publish','drain'),1):
                diff = runs[a][j]-runs[b][j]
                record = stats.setdefault((pattern,NAMES[a],NAMES[b],metric), Counter())
                record['win' if diff>0 else 'loss' if diff<0 else 'tie'] += 1
                for sign,field in ((1,'best'),(-1,'worst')):
                    if field not in record or sign*diff>sign*record[field]:
                        record[field] = diff
                        record[field+'_case'] = signature
    records = []
    for title,d,m,a,b,k,t,hint in WITNESSES:
        runs = demos[d,m,a,b,k]
        require(len(runs)==4,'missing demo')
        records.append(dict(title=title,input=f'{d} {m} {a} {b} {k}',clock=t,hint=hint,runs=runs))
    return totals, stats, flips, records


def outputs(binary):
    totals, stats, flips, records = study(binary)
    rows = [[k,NAMES[i],2*n,totals[k,i,'jobs'],totals[k,i,'publish'],totals[k,i,'drain']]
            for k in ('single','double') for i,(_,n) in enumerate(MODES)]
    yield 'allocation_totals.csv', table('pattern mode slots runs publish drain', rows)
    fields = 'win tie loss best best_case worst worst_case'
    yield 'allocation_pairs.csv', table('pattern baseline candidate metric '+fields,
        (list(key)+[c[k] for k in fields.split()] for key,c in stats.items()))
    require(flips==194,'changed number of reversals')
    source = (ROOT/'examples/allocation.template').read_text()
    yield '../allocation.html', source.replace('@CASES@',json.dumps(records,separators=(',',':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for name,data in outputs(ROOT/'build/arrayscope'):
        path = ROOT/'examples'/name
        if args.check:
            require(path.read_bytes()==data.encode(), name+' differs')
            print('Verified',name)
        else:
            path.write_text(data)
