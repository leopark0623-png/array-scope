"""Compare memory admission, receiver acceptance and publication on matched inputs."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.lend_locks import locked_cases
from examples.read_delay import capture, WATCH
from examples.replay_size import example
from verify.edges import require
from verify.elastic import ledger

HERE = ROOT/'examples'
POLICIES = ('rolling','lend')


def measure(c, packed, n, binary=WATCH):
    events, raw = capture(c,packed,n,binary)
    counts, arrivals, deliveries = ledger(c,events)
    publication = int(events[-1].split()[1])
    require(len(raw)-1 == publication+counts['tail'], 'bad edge count')
    counts.update(runs=1, clocks=publication, edges=len(raw)-1,
                  queue=events.count('wait queue'), reuse=events.count('wait reuse'),
                  holds=sum(e.startswith(('hold ','old ')) for e in events),
                  earlier=sum(a<b for a,b in zip(arrivals,deliveries,strict=True)))
    return counts, arrivals[:2], deliveries[:2], events[-1].split()[2:]


def panel(depth, binary=WATCH):
    totals = {}
    links = ((False,'direct'),(True,'direct'),(True,'serial'),(True,'overlap'))
    cuts = ((0,1),(0,7),(6,7),(9,13))
    for mode in POLICIES:
        old, new, differences = Counter(), Counter(), Counter()
        extremes = {}
        for shape,link,width,ready,reset,packed in product(
                ((1,2,1),(3,8,3)),links,range(1,5),('1','1011','10'),cuts,(False,True)):
            c = replace(example(),shape=shape,oldest=link[0],timing=link[1],
                        depth=depth,width=width,mask=ready,stalls=3,first=reset[0],
                        second=reset[1],sharing=mode)
            base,_,_,x = measure(c,packed,0,binary)
            buf,_,_,y = measure(replace(c,sharing=mode+'_buf'),packed,0,binary)
            require(x==y,'product changed')
            old.update(base)
            new.update(buf)
            delta = buf['clocks']-base['clocks']
            label = 'faster' if delta<0 else 'slower' if delta>0 else 'same'
            differences[label] += 1
            if label!='same' and abs(delta)>abs(extremes.get(label,{}).get('delta',0)):
                extremes[label] = dict(delta=delta, packed=packed, stimulus=c.line().strip(),
                                       before=base['clocks'],after=buf['clocks'])
        totals[mode] = dict(direct=old, buffered=new, changes=differences, examples=extremes)
    return totals


def locks(n,packed):
    counts = Counter()
    for c,b in locked_cases(n,packed):
        before,_,old,x = measure(replace(c,sharing='lend'),packed,n)
        after,a,d,y = measure(replace(c,sharing='lend_buf'),packed,n)
        require(x==y and old[1]==b+1,'changed witness')
        counts.update(runs=1, accepted_by_b=int(a[1]<=b), delivered_by_b=int(d[1]<=b),
                      earlier_result=int(after['clocks']<before['clocks']),
                      later_result=int(after['clocks']>before['clocks']),
                      saved=before['clocks']-after['clocks'])
    return counts


def study():
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(panel,range(1,5)))
        runs = list(pool.map(locks,(0,0,1,1),(False,True,False,True)))
    require([x['runs'] for x in runs]==[27,27,18,17], 'lock population changed')
    return dict(depth=results, locks=runs)


def chart(result):
    rows = result['depth']
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 425" role="img" aria-labelledby="title">',
           '<title id="title">Effect of adding a one-entry response stage by memory queue depth</title>',
           '<rect width="900" height="425" rx="16" fill="#11233a"/>',
           '<g font-family="DejaVu Sans, sans-serif" fill="#f6fbff">']

    def label(x,y,value,size=16,color='#f6fbff',weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{value}</text>')

    label(34,45,'Where does one extra response slot help?',29,weight=700)
    label(34,77,'Reduction in total clocks to result  /  768 matched synthetic inputs per depth and policy',17,'#c0d1e7')
    label(34,121,'Queue depth')
    colors = ('#55e3c4','#fbbd72')
    for j,name in enumerate(('Rolling','Lend')):
        label(187+j*345,121,name,18,colors[j],700)
    for i,row in enumerate(rows):
        y = 165+i*54
        label(74,y,i+1,21,weight=700)
        for j,key in enumerate(POLICIES):
            x = 187+j*345
            a = row[key]['direct']['clocks']
            savings = 100*(a-row[key]['buffered']['clocks'])/a
            for width,fill in ((216,'#293f58'),(54*savings,colors[j])):
                svg.append(f'<rect x="{x}" y="{y-17}" width="{width:.3f}" height="18" fill="{fill}"/>')
            label(x+228,y,f'{savings:.3f}%',17)
    label(34,374,'Scale  0–4%    /    Simulated clocks only    /    Added packet storage  45 logical bits',16,'#c0d1e7')
    label(34,402,'At depth 2, both policies have two regressions of 2 clocks each.',16,'#fbbd72')
    return '\n'.join(svg+['</g></svg>',''])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    result = study()
    outputs = {'elastic.json':json.dumps(result,indent=2,sort_keys=True)+'\n',
               'elastic.svg':chart(result)}
    for name,content in outputs.items():
        if args.check:
            require((HERE/name).read_text()==content,'stale '+name)
        else:
            (HERE/name).write_text(content)
    print('Verified four depths, two policies and four groups of locked replies.')


if __name__=='__main__':
    main()
