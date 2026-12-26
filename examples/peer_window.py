"""Vary reservation depth while holding both channels and sink timing fixed."""
import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.two_clients import CASES, audit, chain, measure, pulse, require, transactions, wire

DATA = ROOT / 'examples' / 'peer_window-data.js'
# (request, return, sink) periods and example phases, reads, start, latency
SETS = dict(contest=((10,1,16), (0,0,10), 12,10,10),
            overlap=((7,10,11), (1,4,7), 20,10,18))


def lifetimes(j):
    p, sink = j['peer'], j['peer_sink']
    grants = [t for t,v in enumerate(p) if v[1]]
    transfers = sorted((v[2],t) for t,v in enumerate(p) if v[3])
    require([seq for seq,t in transfers]==list(range(len(grants))), 'missing or repeated reply')
    replies = [t for seq,t in transfers]
    accepted = [t for t,v in enumerate(sink) if v[2]]
    rows = list(zip(grants, replies, accepted, strict=True))
    require(all(g<r<=a for g,r,a in rows), 'invalid lifetime')
    require(sum(s[3] for s in sink)==sum(a-g for g,r,a in rows), 'credit integral')
    require(sum(s[4] for s in sink)==sum(a-r for g,r,a in rows), 'buffer integral')
    for t, (seq, data, fire, live, held) in enumerate(sink):
        if seq>=0 and not fire:
            require(t+1<len(sink) and sink[t+1][:2]==[seq,data], 'unstable sink')
        if fire:
            require(t==accepted[seq] and data==0xa50000ff+255*seq, 'wrong word')
    return rows


def run(name, depth, phases=None, words=1, resets=None):
    periods, default, count, start, latency = SETS[name]
    q, a, ready = (pulse(n,i) for n,i in zip(periods, phases or default, strict=True))
    base = CASES['pressure']
    cfg = replace(base, service=(q,a), words=words, resets=base.resets if resets is None else resets,
                  peer=('rr',count,start,latency,0,depth,ready))
    j, info = measure(chain(),cfg)
    require(wire(j)==bytes.fromhex('82 00 10 01 '*3+'82 00 10 81'), 'trace bytes')
    audit(j,cfg)
    rows = lifetimes(j)
    trace = transactions(j,cfg)['rows']
    end = max(info['delivered'][-1], max(row[5] for row in trace))+1
    require(info['joint']==max(info['publish'],end,rows[-1][2]+1), 'drain')
    holds = []
    for t,r in enumerate(j['coupled'][:info['publish']]):
        if not r[19]:
            if not holds or holds[-1][1]!=t:
                holds.append([t,t])
            holds[-1][1] += 1
    return dict(holds=holds, depth=depth, matrix=info['publish'], peer=rows[-1][2]+1, joint=info['joint'],
                trace=end, rows=rows, reads=trace, delivered=info['delivered'],
                slotClocks=sum(a-g for g,r,a in rows), peak=max(s[4] for s in j['peer_sink']))


def sweep(name):
    periods, phases, *_ = SETS[name]
    runs = [run(name,d) for d in (1,2,4,8)]
    delta = []
    for pos in product(*(range(n) for n in periods)):
        x, y = (run(name,d,pos) for d in (1,4))
        delta.append(y['joint']-x['joint'])
    counts = [sum(d<0 for d in delta), delta.count(0), sum(d>0 for d in delta)]
    print(name, counts, min(delta), max(delta), flush=True)
    control = [run(name,d,words=2) for d in (1,2,4,8)]
    return dict(periods=periods, phases=phases, runs=runs, control=control, counts=counts,
                resets=CASES['pressure'].resets)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--case', choices=SETS)
    group.add_argument('--write', action='store_true')
    opts = parser.parse_args()
    if opts.case:
        print(json.dumps([run(opts.case,d) for d in (1,2,4,8)], indent=2))
    else:
        data = {key:sweep(key) for key in SETS}
        js = 'const peerWindowData = '+json.dumps(data,separators=(',',':'))+';\n'
        if opts.write:
            DATA.write_text(js)
        else:
            require(DATA.read_text()==js, 'stale peer window examples')
