"""Reproduce the offline replay comparison and the four matched panels."""
import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.read_delay import capture
from examples.replay_size import example, WATCH
from examples.rolling_panel import audit_deadlines, panel, times
from verify.edges import require
from verify.watch import check

GRID = tuple(product((0,1),('1','1011')))
HERE = ROOT/'examples'


def trace(c,binary):
    events = subprocess.check_output([binary,'--packed','--slow-read','1'],
                                     input=c.line(),text=True,timeout=10).splitlines()
    check(c,events,packed=True,slow_read=1)
    if c.sharing=='rolling':
        audit_deadlines(c,events)
    if events[-1]=='unproven':
        require(c.sharing=='greedy' and c.delay==61,'unexpected refusal')
        end = None
    else:
        require(capture(c,True,1,binary)[0]==events,'observer effect')
        _,end,value = events[-1].split()
        end = int(end)
        require(int(value)==-25184,'wrong dot product')
    # A refusal follows the last transfer without a closing tick.
    rows, edge = [], []
    for line in events[:-1]:
        edge.append(line)
        if line.startswith(('tick ','tail ','reset ')):
            require(int(line.split()[1])==len(rows),'missing edge')
            rows.append(edge)
            edge = []
    if edge:
        require(end is None,'incomplete record')
        rows.append(edge+['unproven'])
    return dict(stimulus=c.line().strip(),originals=times(events)[0],end=end,rows=rows)


def witnesses(binary=WATCH):
    result = {}
    for key,d,m,t in [('gap',61,'1',1),('collision',10,'1011',1),('copy',10,'0111',17),
                      ('original',9,'1110',16),('tail',2,'1',1)]:
        c = replace(example(),delay=d,mask=m,second=t)
        result[key] = dict(mask=m,greedy=trace(c,binary),
                           rolling=trace(replace(c,sharing='rolling'),binary))
    return result


def totals(data):
    from collections import Counter
    previous = json.loads((HERE/'replay_panel.json').read_text())
    stats = Counter()
    require(data.keys()==previous.keys(),'missing condition')
    for key,row in data.items():
        for old,new in [('original','common_pairs'),('over_cap','over_cap'),('replayed','within_cap')]:
            require(previous[key][old]==row[new],'changed cohort')
        require(row['pairs']==row['common_pairs']+row['over_cap']+row['within_cap'] and
                sum(row.get(k,0) for k in ('faster','equal','slower'))==2*row['common_pairs'],
                'partition mismatch')
        for k,v in row.items():
            if k.startswith('max_'):
                stats[k] = max(stats[k],v)
            else:
                stats[k] += v
    return dict(stats)


def collision_chart(c):
    """Summarize the packed collision from the same checked clock records."""
    colors = {'hold':'#ffcd85','hold-copy':'#ffcd85','take':'#a8ccff','discard':'#80e3c8'}
    names = {'hold':'Hold B','hold-copy':'Hold copy A','take':'Accept B','discard':'Copy'}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="314" viewBox="0 0 900 314" role="img">',
           '<title>Rolling replay delays the second original by one clock</title>',
           '<desc>At clock 17 READY is low. Greedy holds original B while rolling holds copy A.</desc>',
           '<rect width="900" height="314" rx="16" fill="#101924"/>',
           '<g font-family="DejaVu Sans, sans-serif">']

    def label(x,y,s,size=16,color='#d8e3ec',anchor='middle'):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" text-anchor="{anchor}" font-size="{size}">{s}</text>')

    label(26,41,'One response port, two requests at clock 17',25,'#ffffff','start')
    label(26,72,'Packed parity   /   20-clock lifetime   /   Synthetic C++ trace',16,'#9ab5cf','start')
    label(92,117,'Policy')
    label(805,117,'Result')
    for i in range(4):
        t = i+17
        label(219+142*i,117,f'{t}  ·  RDY {c["mask"][t%len(c["mask"])]}')
    for j,key in enumerate(('greedy','rolling')):
        trace = c[key]
        y = 131+66*j
        label(92,y+34,key.title(),18)
        label(805,y+34,str(trace['end'])+' clocks',17)
        for i in range(4):
            row = trace['rows'][i+17]
            op,seq = next((f[0],f[3]) for f in map(str.split,row) if f[0] in names)
            s = names[op]+(' '+'AB'[int(seq)] if op=='discard' else '')
            svg.append(f'<rect x="{153+142*i}" y="{y}" width="132" height="55" rx="6" fill="{colors[op]}"/>')
            label(219+142*i,y+34,s,16,'#101924')
    label(26,291,'A and B label the first two replies. Both schedules publish the same dot product (−25,184).',
          16,'#d8e3ec','start')
    return '\n'.join(svg+['</g></svg>',''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--sweep',action='store_true')
    args = parser.parse_args()

    def emit(path,s):
        if args.check:
            require(path.read_text()==s,f'stale {path.name}')
        else:
            path.write_text(s)

    path = HERE/'rolling_panel.json'
    data = ({f'{n}/{m}':panel(n,m) for n,m in GRID} if args.sweep
            else json.loads(path.read_text()))
    counts = totals(data)
    if args.sweep:
        emit(path,json.dumps(data,indent=2,sort_keys=True)+'\n')
    payload = dict(counts=counts,cases=witnesses())
    emit(HERE/'rolling_cases.js','const rollingData = '+json.dumps(payload,sort_keys=True)+';\n')
    emit(HERE/'rolling.svg',collision_chart(payload['cases']['collision']))
    print(counts)


if __name__=='__main__':
    main()
