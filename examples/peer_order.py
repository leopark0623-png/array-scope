"""Compare return arbitration at equal reservation depth and identical delays."""
import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.peer_window import (CASES, audit, chain, lifetimes, measure, pulse,
                                  require, transactions, wire)

DATA = ROOT/'examples'/'peer_order-data.js'
# Request, response and sink periods, phases, count, start, repeating delays
CASES_BY_NAME = dict(reset=((6,6,9),(5,5,8),8,12,(45,1,1,1)),
                     blocked=((5,12,9),(4,6,5),20,8,(39,1,1,1)),
                     reuse=((5,14,2),(0,13,1),8,0,(2,14,46,38)))
MODES = ('ordered','tagged','oldest')


def inspect(job, info, cfg):
    audit(job,cfg)
    require(wire(job)==bytes.fromhex('82 00 10 01 '*3+'82 00 10 81'), 'trace stream')
    trace = transactions(job,cfg)['rows']
    lifespans = lifetimes(job)
    pattern = cfg.peer[8]
    reads = []
    offered = {}
    for t,(_,_,seq,fire) in enumerate(job['peer']):
        if seq>=0:
            offered.setdefault(seq,t)
            if not fire:
                require(job['peer'][t+1][2]==seq, 'unstable return')
    for i,(g,r,a) in enumerate(lifespans):
        due = g+pattern[i%len(pattern)]
        require(g<due<=offered[i]<=r<=a,'event order')
        reads.append([g,due,offered[i],r,a])
    # Integrate the time that a reply is present but cannot be the head.
    blocked = sum(max(0,lifespans[i-1][2]+1-r) for i,(g,r,a) in enumerate(lifespans) if i)
    total = 0
    for seq,word,fire,live,stored in job['peer_sink']:
        # Count immediately after return and before the sink handshake.
        total += stored+fire-int(seq>=0)
    require(total==blocked, 'waiting behind prior reads')
    end = max(info['delivered'][-1],max(r[5] for r in trace))+1
    require(max(end,reads[-1][-1]+1,info['publish'])==info['joint'], 'joint completion')
    return dict(mode=cfg.peer[7],reads=reads,trace=trace,blocked=blocked,
                matrix=info['publish'],peer=reads[-1][-1]+1,joint=info['joint'],
                buffer=sum(a-r for g,r,a in lifespans))


def compare(name, phases=None, resets=None):
    periods, default, count, start, pattern = CASES_BY_NAME[name]
    req,ret,sink = (pulse(n,i) for n,i in zip(periods, phases or default,strict=True))
    base = CASES['pressure']
    runs = []
    for mode in MODES:
        cfg = replace(base,service=(req,ret),resets=base.resets if resets is None else resets,
                      peer=('rr',count,start,pattern[0],0,4,sink,mode,pattern))
        job,info = measure(chain(),cfg)
        runs.append(inspect(job,info,cfg))
    return runs


def sweep(name):
    periods, phases, *_ = CASES_BY_NAME[name]
    results = []
    for pos in product(*(range(k) for k in periods)):
        results.append([r['joint'] for r in compare(name,pos)])
    summary = []
    for i,j in [(1,0),(2,0),(2,1)]:
        diffs = [row[i]-row[j] for row in results]
        summary.append([sum(x<0 for x in diffs),diffs.count(0),sum(x>0 for x in diffs),
                        min(diffs),max(diffs)])
    print(name,summary,flush=True)
    return dict(periods=periods,phases=phases,runs=compare(name),summary=summary,
                resets=CASES['pressure'].resets)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--case',choices=CASES_BY_NAME)
    action.add_argument('--write',action='store_true')
    args = parser.parse_args()
    if args.case:
        print(json.dumps(compare(args.case),indent=2))
    else:
        data = {name:sweep(name) for name in CASES_BY_NAME}
        js = 'const peerOrderData = '+json.dumps(data,separators=(',',':'))+';\n'
        if args.write:
            DATA.write_text(js)
        else:
            require(DATA.read_text()==js,'stale order replay')
