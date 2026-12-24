"""Measure the cost of registering the issue-credit return path."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.capacity import (HERE, LINKS, WATCH, audit, batch_run, compare_cap,
                               grid, HEADER, ledger, parse, records, require, visible)
from verify.return_credits import check_returns


def variants(c):
    for d in range(1,5):
        for delay in (0,1):
            direct = replace(c,depth=d,feedback=delay)
            yield ('queue',d,delay),direct
            if d<4:
                stage = replace(direct,sharing=c.sharing+'_buf')
                yield ('stage',d,delay),stage
                yield ('capped',d,delay),replace(stage,combined=True)


def run_group(c,packed,binary=WATCH,jobs=None):
    if jobs is None:
        jobs = dict(variants(c))
    cmd = '--packed' if packed else '--sideband'
    out,pins = batch_run(binary,list(jobs.values()),cmd,'--slow-read','0')
    empty,*samples = pins.split(HEADER+'\n')
    require(not empty,'missing pin header')
    metrics,traces = {},{}
    reference = None
    for (key,job),events,csv in zip(jobs.items(),records(out),samples,strict=True):
        require(parse(job.line())==job,'stimulus round trip')
        report = audit(job,[HEADER,*csv.splitlines()],events,packed=packed,slow_read=0)
        require(not report['first'] and not report['changes'],'wrong operands')
        if reference is None:
            reference = report['product']
        require(report['product']==reference,'changed product')
        counts,_,_ = ledger(job,events)
        require(report['publication']+counts['tail']==report['edges'],'tail accounting')
        traces[key] = csv,list(visible(events))
        metrics[key] = dict(clocks=report['publication'],tail=counts['tail'],
                            reuse=events.count('wait reuse'),queue=events.count('wait queue'),
                            edges=report['edges'],**check_returns(job,events))
    for kind,d,setting in jobs:
        if kind=='capped':
            compare_cap(traces['queue',d,setting],traces['capped',d,setting])
    return metrics


def part(link):
    return [(c.line().strip(),p,run_group(c,p)) for c,p in grid(link)]


def summarize(rows,kind,d):
    totals = [Counter(),Counter()]
    hist = Counter()
    changes = {}
    for line,packed,m in rows:
        a,b = (m[kind,d,i] for i in (0,1))
        totals[0].update(a)
        totals[1].update(b)
        diff = b['clocks']-a['clocks']
        hist[diff] += 1
        if diff and diff not in changes:
            jobs = dict(variants(parse(line)))
            changes[diff] = dict(packed=packed,clocks=[a['clocks'],b['clocks']],
                                 lines=[jobs[kind,d,i].line().strip() for i in (0,1)])
    return dict(immediate=dict(totals[0]),registered=dict(totals[1]),
                faster=sum(v for k,v in hist.items() if k<0),same=hist[0],
                slower=sum(v for k,v in hist.items() if k>0),
                best=changes.get(min(hist)),worst=changes.get(max(hist)))


def study():
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [r for chunk in pool.map(part,LINKS) for r in chunk]
    require(len(rows)==768,'grid changed')
    previous = json.loads((HERE/'capacity.json').read_text())['totals']
    results = {}
    for kind,d,delay in rows[0][2]:
        if delay:
            continue
        name = kind+str(d)
        results[name] = row = summarize(rows,kind,d)
        require(all(row['immediate'][k]==previous[name][k]
                    for k in ('clocks','edges','tail','queue','reuse')), 'baseline changed')
    edges = sum(r[key]['edges'] for r in results.values() for key in ('immediate','registered'))
    return dict(inputs=len(rows),runs=len(rows)*len(rows[0][2]),edges=edges,results=results)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    path = HERE/'return_credits.json'
    result = study()
    text = json.dumps(result,sort_keys=True,indent=2)+'\n'
    if args.check:
        require(path.read_text()==text,'stale credit study')
    else:
        path.write_text(text)
    print(result['runs'],'checked runs,',result['edges'],'edges')
