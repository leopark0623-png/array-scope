"""Sweep all four phases of a periodic return grant, independent of READY."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.capacity import HERE, LINKS, WATCH, grid, parse, require
from examples.return_credits import run_group

MASKS = ('1000','0100','0010','0001')
DESIGNS = ((1,1),(2,1),(2,2))
PATHS = ('queue','capped','stage')


def variants(c,mask):
    jobs = {}
    for size,width in DESIGNS:
        for path in PATHS:
            setting = size,width,mask
            jobs[path,3,setting] = replace(c,depth=3,feedback=1,sink=setting,
                    sharing=c.sharing+('_buf' if path!='queue' else ''),combined=path=='capped')
    return jobs


def run(c,packed,mask,binary=WATCH):
    return run_group(c,packed,binary,variants(c,mask))


def part(link):
    return [(c.line().strip(),p,mask,run(c,p,mask)) for c,p in grid(link) for mask in MASKS]


def summarize(rows,path):
    result = {}
    maxima = ('peak','first_delay','max_age')
    for size,width in DESIGNS:
        totals = Counter()
        for _,_,mask,m in rows:
            row = m[path,3,(size,width,mask)]
            totals.update({k:v for k,v in row.items() if k not in maxima})
            for k in maxima:
                totals[k] = max(totals[k],row[k])
        require(totals['arrivals']==totals['releases'],'incomplete recovery')
        result[f'{size}x{width}'] = dict(totals)
    for before,after,label in [(0,1,'storage'),(1,2,'bandwidth')]:
        hist = Counter()
        examples = {}
        for line,packed,mask,m in rows:
            keys = [(path,3,(*DESIGNS[i],mask)) for i in (before,after)]
            a,b = [m[k] for k in keys]
            change = b['clocks']-a['clocks']
            hist[change] += 1
            if change and change not in examples:
                jobs = variants(parse(line),mask)
                examples[change] = dict(lines=[jobs[k].line().strip() for k in keys],
                                        packed=packed,clocks=[a['clocks'],b['clocks']],
                                        idle=[a['edges'],b['edges']])
        result[label] = dict(faster=sum(v for k,v in hist.items() if k<0),
                             same=hist[0],slower=sum(v for k,v in hist.items() if k>0),
                             best=examples.get(min(hist)),worst=examples.get(max(hist)))
    return result


def study():
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [r for group in pool.map(part,LINKS) for r in group]
    require(len(rows)==3072,'grid changed')
    return dict(comparisons=len(rows),runs=len(rows)*len(PATHS)*len(DESIGNS),
                edges=sum(x['edges'] for *_,m in rows for x in m.values()),
                paths={path:summarize(rows,path) for path in PATHS})


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    data = study()
    out = HERE/'credit_sink.json'
    content = json.dumps(data,sort_keys=True,indent=2)+'\n'
    if args.check:
        require(out.read_text()==content,'stale sink study')
    else:
        out.write_text(content)
    print(data['runs'],'runs,',data['edges'],'checked edges')
