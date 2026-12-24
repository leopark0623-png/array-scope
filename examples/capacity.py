"""Separate outstanding capacity, response placement and tag priority."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.elastic import HERE, WATCH, example, ledger, require
from examples.parity_panel import batch_run
from examples.rolling_panel import records
from verify.ingress import HEADER
from verify.source_bytes import audit
from verify.witness import parse

DEPTHS = (1,2,3)
LINKS = ((False,'direct'),(True,'direct'),(True,'serial'),(True,'overlap'))


def grid(link):
    for shape,width,ready,reset,packed in product(
            ((1,2,1),(3,8,3)),range(1,5),('1','1011','10'),
            ((0,1),(0,7),(6,7),(9,13)),(False,True)):
        yield replace(example(),shape=shape,oldest=link[0],timing=link[1],
                      width=width,mask=ready,stalls=3,first=reset[0],
                      second=reset[1],sharing='lend'),packed


def variants(c):
    for rotation in (False,True):
        for d in (*DEPTHS,4):
            direct = replace(c,depth=d,alternate_tags=rotation)
            yield ('queue',d,rotation),direct
            if d<4:
                stage = replace(direct,sharing='lend_buf')
                yield ('stage',d,rotation),stage
                yield ('capped',d,rotation),replace(stage,combined=True)


def visible(events):
    """Hide only the private handoff and the queue-local beat occupancy."""
    for line in events:
        if not line.startswith('admit '):
            yield line.rsplit(' ',1)[0] if line.startswith('beat ') else line


def compare_cap(direct,capped):
    require(direct[0]==capped[0], 'different receiver pins at equal capacity')
    require(direct[1]==capped[1], 'different public events at equal capacity')


def run_group(c,packed,binary=WATCH):
    jobs = dict(variants(c))
    cmd = '--packed' if packed else '--sideband'
    out,pins = batch_run(binary,list(jobs.values()),cmd,'--slow-read','0')
    empty,*samples = pins.split(HEADER+'\n')
    require(not empty,'missing header')
    traces,metrics = {},{}
    product_ref = None
    for (key,job),events,csv in zip(jobs.items(),records(out),samples,strict=True):
        require(parse(job.line())==job,'stimulus round trip')
        report = audit(job,[HEADER,*csv.splitlines()],events,packed=packed,slow_read=0)
        require(not report['first'] and not report['changes'],'wrong operands')
        if product_ref is None:
            product_ref = report['product']
        require(product_ref==report['product'],'changed product')
        counts,a,b = ledger(job,events)
        require(report['publication']+counts['tail']==report['edges'],'tail accounting')
        traces[key] = csv,list(visible(events))
        metrics[key] = dict(clocks=report['publication'],tail=counts['tail'],
                            reuse=events.count('wait reuse'),queue=events.count('wait queue'),
                            ahead=sum(x<y for x,y in zip(a,b,strict=True)),
                            edges=report['edges'])
    for d,rr in product(DEPTHS,(False,True)):
        compare_cap(traces['queue',d,rr],traces['capped',d,rr])
    return metrics


def part(link):
    return [(c.line().strip(),p,run_group(c,p)) for c,p in grid(link)]


def compare(rows,base,test):
    delta,tail = Counter(),Counter()
    cases = {}
    for line,packed,metrics in rows:
        a,b = metrics[base],metrics[test]
        change = b['clocks']-a['clocks']
        delta[change] += 1
        tail[b['tail']-a['tail']] += 1
        if change and change not in cases:
            jobs = dict(variants(parse(line)))
            cases[change] = dict(lines=[jobs[key].line().strip() for key in (base,test)],
                                 packed=packed,before=a,after=b)
    return dict(faster=sum(n for k,n in delta.items() if k<0),same=delta[0],
                slower=sum(n for k,n in delta.items() if k>0),
                delta=sum(k*n for k,n in delta.items()),
                longer_tail=sum(n for k,n in tail.items() if k>0),
                best=cases.get(min(delta)),worst=cases.get(max(delta)))


def study():
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [r for chunk in pool.map(part,LINKS) for r in chunk]
    require(len(rows)==768,'grid changed')
    result = dict(inputs=len(rows),runs=len(rows)*20,totals={},changes={})
    previous = json.loads((HERE/'elastic.json').read_text())['depth']
    for key in rows[0][2]:
        kind,d,rr = key
        totals = Counter()
        for _,_,runs in rows:
            totals.update(runs[key])
        name = kind+str(d)+('_rr' if rr else '')
        result['totals'][name] = dict(totals)
        if not rr:
            prev = previous[d-1]['lend']['buffered' if kind=='stage' else 'direct']
            require(all(totals[k]==prev[k] for k in ('clocks','tail','reuse','queue','edges')),
                    'baseline changed')
            if kind!='capped':
                result['changes'][name+'_to_rr'] = compare(rows,key,(kind,d,True))
    for d,rr in product(DEPTHS,(False,True)):
        name = 'stage'+str(d)+('_rr' if rr else '')
        result['changes'][name+'_vs_deeper'] = compare(rows,('queue',d+1,rr),('stage',d,rr))
    result['edges'] = sum(v['edges'] for v in result['totals'].values())
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    path = HERE/'capacity.json'
    result = study()
    text = json.dumps(result,sort_keys=True,indent=2)+'\n'
    if args.check:
        require(path.read_text()==text,'stale capacity study')
    else:
        path.write_text(text)
    print(result['runs'],'checked runs and',6*result['inputs'],'equal-capacity trace pairs')
