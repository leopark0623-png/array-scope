"""Match two sender contracts to a current-READY baseline on the same jobs."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.pair_study import Case, capture, panel, sources, table
from verify.edges import require
from verify.guarantee import game


def contracts():
    for h in range(1,10):
        for gap,a,b,s,r in product(range(1,h+2),range(1,h+1),range(1,h+1),range(6),range(4)):
            yield gap,h,a,b,s,r


def sweep(binary):
    cases = list(contracts())
    raw = subprocess.check_output([binary.with_name('guarantee')],
        input=''.join(' '.join(map(str,c))+'\n' for c in cases),text=True,timeout=30)
    rows = {}
    for c,line in zip(cases,raw.splitlines(),strict=True):
        a,b,adaptive = game(*c)
        mask = int(line)
        require(mask==a+2*b and adaptive==bool(mask),f'disagreement on {c}')
        rows.setdefault(c[1],Counter())[mask] += 1
    return rows


def stall_cap(mask):
    require(isinstance(mask,str) and 1<=len(mask)<=64 and '1' in mask
            and not set(mask)-set('01'),'invalid READY mask')
    # Each reset can erase one READY edge. Maximize the number of low
    # observations up to the third high, over every possible starting phase.
    def lows(start):
        t,high = start,0
        while high<3:
            high += mask[t%len(mask)]=='1'
            t += 1
        return t-start-3
    return max(lows(i) for i in range(len(mask)))


def jobs():
    for c in panel():
        if c.tags==2:
            base = Case(2,c.delay,c.mask,c.first,c.second,'pool','double',20,1,11,1)
            yield base
            yield replace(base,stalls=12,resets=2)
            tight = replace(base,stalls=stall_cap(c.mask),resets=2)
            yield tight
            yield replace(tight,earliest=True)


def compare(binary):
    records = [Counter() for _ in range(3)]
    deltas = Counter()
    runs = iter(capture(binary,jobs()))
    for c,ref,_,prefix in runs:
        a,b = sources(prefix)
        accepted = []
        times = []
        for row in records:
            case,t,q,lines = next(runs)
            require(sources(lines)==(a,b),'changed transfer prefix')
            row['jobs'] += 1
            accepted.append(t is not None)
            times.append(t)
            if t is None:
                require(lines[-1]=='unproven','wrong rejection')
                row['unproven'] += 1
                row['feasible_rejects'] += ref is not None
                continue
            require(ref is not None and sum(l.startswith('discard ') for l in lines)==2,
                    'guarantee failed')
            x,y,_ = game(b-a,20,11,1,case.stalls,2)
            row['either' if x and y else 'only_A' if x else 'only_B'] += 1
            row.update(admitted=1,baseline=ref,publish=t,clocks=q)
            row['faster' if t<ref else 'slower' if t>ref else 'tie'] += 1
        require(not accepted[0] or accepted[1],'tighter contract lost a grant')
        require(accepted[1]==accepted[2],'tie policy changed admission')
        if accepted[1]:
            diff = times[1]-times[2]
            deltas['win' if diff>0 else 'loss' if diff<0 else 'tie'] += 1
            for sign,k in ((1,'best'),(-1,'worst')):
                if k not in deltas or sign*diff>sign*deltas[k]:
                    deltas[k] = diff
                    deltas[k+'_input'] = case.line().strip()
    require(all(s['jobs']==8370 for s in records),'incomplete sweep')
    return records,deltas


def chart():
    """Each cell shows how many clocks the tighter deadline can spare."""
    navy,muted = '#102d46','#436076'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1020 288" role="img">',
           '<title>Only B can lead at gaps 1–4. Neither order works at 5. Only A can lead at 6–17.</title>',
           '<rect width="1020" height="288" fill="#edf3f6"/>']

    def label(x,y,msg,size=17,color=navy,anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" text-anchor="{anchor}" '
                   f'font-family="DejaVu Sans,sans-serif" font-size="{size}">{msg}</text>')

    label(26,38,'Worst-case slack before the tighter first-offer deadline',26)
    label(26,69,'Lifetime 20   /   Delays 11 and 1   /   Up to 12 stalls per copy and 2 resets total',17,muted)
    label(26,110,'Gap',17,muted)
    label(26,156,'A first')
    label(26,206,'B first')
    for gap in range(1,20):
        x=159+45*(gap-1)
        label(x,110,str(gap),17,navy,'middle')
        wins=game(gap,20,11,1,12,2)
        a=max(1,11-gap)
        margins=(min(18-gap-a,18-a-13),min(17,18-gap-max(a,14)))
        for i,m in enumerate(margins):
            require((m>=0)==wins[i],'slack disagrees with game')
            fill,ink=('#086860','white') if m>=0 else ('#f9dfd5','#882c16')
            y=128+50*i
            svg.append(f'<rect x="{x-21}" y="{y}" width="42" height="42" rx="5" fill="{fill}"/>')
            label(x,y+28,str(m),17,ink,'middle')
    label(26,260,'Zero meets the deadline exactly. At gap 5, both orders can miss by one clock.',18)
    return chr(10).join(svg+['</svg>',''])


def outputs(binary):
    yield 'guarantee.svg',chart()
    counts = sweep(binary)
    yield 'guarantee_game.csv',table('lifetime neither only_A only_B either',
        ([h]+[r[i] for i in range(4)] for h,r in counts.items()))
    fields = 'jobs admitted unproven feasible_rejects only_A only_B either baseline publish clocks faster tie slower'
    records,deltas = compare(binary)
    yield 'guarantee.csv',table('contract '+fields,
        ([name]+[r[k] for k in fields.split()]
         for name,r in zip(('uniform','per_mask','early'),records,strict=True)))
    fields = 'win tie loss best best_input worst worst_input'
    yield 'guarantee_ties.csv',table(fields,[[deltas[k] for k in fields.split()]])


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
