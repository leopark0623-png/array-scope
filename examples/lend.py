"""Explore reset phase and service limits for a three-read signed dot product."""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.lend_panel import panel
from examples.read_delay import capture
from examples.replay_size import example, WATCH
from examples.rolling import GRID, HERE
from examples.rolling_panel import audit_deadlines
from verify.edges import require
from verify.watch import predict

MASKS = ('10','01','1011')
BUDGETS = ((20,1),(20,2),(15,2))


def trial(c,binary=WATCH):
    expected = []
    error = None
    try:
        expected.extend(predict(c,packed=True,slow_read=1))
    except ValueError as exc:
        error = str(exc)
        require(error in ('copy stall limit exceeded','original stall limit exceeded'),
                'unexpected oracle rejection')
    if error:
        r = subprocess.run([binary,'--packed','--slow-read','1'],input=c.line(),
                           text=True,capture_output=True,timeout=10)
        require(r.returncode==2 and r.stderr.strip()==error and r.stdout.splitlines()==expected,
                'wrong refusal or divergent prefix')
        end = None
        lines = expected
    else:
        events,_ = capture(c,True,1,binary)
        audit_deadlines(c,events)
        _,clock,value = events[-1].split()
        require(int(value)==-29708,'wrong product')
        end = int(clock)
        lines = events[:-1]
    rows,edge = [],[]
    for line in lines:
        edge.append(line)
        if line.startswith(('tick ','tail ','reset ')):
            require(int(line.split()[1])==len(rows),'lost clock')
            rows.append(edge)
            edge = []
    if error:
        rows.append(edge+[error])
    else:
        require(not edge,'trailing events')
    return dict(end=end,error=error,queue=lines.count('wait queue'),rows=rows)


def sweep(binary=WATCH):
    # Intern repeated rows and traces across policies and budgets.
    rows,ids,traces,cells = {},{},[],{}
    for h,s in BUDGETS:
        for m in MASKS:
            key = f'{h}/{s}/{m}'
            cells[key] = []
            for t in range(1,21):
                pair = []
                for mode in ('rolling','lend'):
                    c = replace(example(3),delay=10,mask=m,second=t,sharing=mode,
                                stalls=s,lifetime=h)
                    result = trial(c,binary)
                    result['rows'] = [rows.setdefault('\n'.join(row),len(rows))
                                      for row in result['rows']]
                    identity = json.dumps(result,sort_keys=True)
                    if identity not in ids:
                        ids[identity] = len(traces)
                        traces.append(result)
                    pair.append(ids[identity])
                cells[key].append(pair)
    return dict(rows=list(rows),traces=traces,cells=cells)


def differences(data,key):
    for pair in data['cells'][key]:
        a,b = (data['traces'][j]['end'] for j in pair)
        yield None if a is None or b is None else b-a


def totals(data):
    control = json.loads((HERE/'rolling_panel.json').read_text())
    require(data.keys()==control.keys(),'incomplete panel')
    counts = Counter()
    for key,result in data.items():
        r = result['stats']
        old = control[key]
        require(r['runs']==2*old['pairs'] and r['late_before']==old['delayed']
                and r['rolling_observed']==old['side_edges']+old['packed_edges']
                and r['lend_observed']==r['side_edges']+r['packed_edges']
                and r['runs']==sum(r.get(k,0) for k in ('equal','slower','faster'))
                and r['late_before']==sum(r.get('late_'+k,0) for k in ('equal','slower','faster')),
                'inconsistent cohort')
        for name,value in r.items():
            if name=='max_age':
                counts[name] = max(counts[name],value)
            else:
                counts[name] += value
    return dict(counts)


def chart(data):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 380" width="980" height="380" role="img">',
           '<title>Effect of giving a waiting original priority at a shared response port</title>',
           '<desc>READY alternates high and low. With H 20 and S 1, resetting at 1 saves two clocks. Resetting at 19 costs two clocks.</desc>',
           '<rect width="980" height="380" rx="15" fill="#101924"/>',
           '<g font-family="DejaVu Sans, sans-serif">']

    def text(x,y,message,size=16,color='#deebfa',anchor='start'):
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}">{message}</text>')

    text(26,42,'When does an earlier reply cost time?',29,'white')
    text(26,75,'Lend minus Rolling in clocks   /   Packed parity   /   READY 10   /   Synthetic dot product',17)
    text(26,119,'Reset clock',15)
    for i in range(20):
        text(174+40*i,119,i+1,15,anchor='middle')
    for j,(h,s) in enumerate(BUDGETS):
        y = 132+49*j
        text(26,y+27,f'H {h}   ·   S {s}')
        for i,d in enumerate(differences(data,f'{h}/{s}/10')):
            x = 156+40*i
            color = '#e5a3d7' if d is None else '#78dfc4' if d<0 else '#ffb57a' if d else '#374d63'
            out.append(f'<rect x="{x}" y="{y}" width="36" height="43" rx="5" fill="{color}"/>')
            text(x+18,y+28,'×' if d is None else f'{d:+}' if d else '0',17,
                 'white' if d==0 else '#101924','middle')
    for x,msg,col in [(26,'− Faster','#78dfc4'),(157,'0 Tied','#deebfa'),(266,'+ Slower','#ffb57a'),
                      (402,'× Stall limit exceeded, no timing comparison','#e5a3d7')]:
        text(x,312,msg,17,col)
    text(26,352,'H limits first-offer age. S limits low READY samples per packet during copy service.',16)
    return '\n'.join(out+['</g></svg>',''])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true')
    p.add_argument('--sweep',action='store_true',help='also replay the large matched panel')
    args = p.parse_args()

    def emit(path,text):
        if args.check:
            require(path.read_text()==text,f'stale {path.name}')
        else:
            path.write_text(text)

    data = sweep()
    for key in data['cells']:
        print(key,Counter(differences(data,key)))
    emit(HERE/'lend_cases.js','const lendData = '+json.dumps(data,separators=(',',':'))+';\n')
    emit(HERE/'lend.svg',chart(data))
    path = HERE/'lend_panel.json'
    if args.sweep:
        large = {f'{n}/{m}':panel(n,m) for n,m in GRID}
        print(totals(large))
        emit(path,json.dumps(large,sort_keys=True,indent=2)+'\n')
    else:
        print(totals(json.loads(path.read_text())))


if __name__=='__main__':
    main()
