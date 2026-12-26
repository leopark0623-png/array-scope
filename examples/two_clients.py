"""Compare alternate reservations with round robin at identical port capacity."""
import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.keep_slots import BURST, LOSS, audit, chain, measure, require, wire
from examples.port_phase import pulse, transactions

DATA = ROOT / 'examples' / 'two_clients-data.js'
BASE = replace(LOSS, keep_head=True, keep_slots=True, service=('1000', '100'))
CASES = dict(reset=BASE, earlier=replace(BASE, resets=(*BASE.resets[:-1], 214)),
             clean=replace(BASE, resets=()),
             pressure=replace(BURST, words=1, stage=0, keep_head=True,
                              keep_slots=True, service=BASE.service))


def summarize(job, info, cfg):
    audit(job, cfg)
    rows = transactions(job, cfg)['rows']
    start = cfg.peer[2]
    latency, gap = cfg.peer[3:]
    peer = []
    events = []
    lost = [[0, 0], [0, 0]]
    peak = [[0, 0], [0, 0]]
    collisions = [0, 0]
    for t, (r, s, p) in enumerate(zip(job['coupled'], job['service'], job['peer'], strict=True)):
        if p[1]:
            peer.append([start, t, t+latency])
        if p[3]:
            peer[-1].append(t)
            start = t+1+gap
        for ch, (valid, fired) in enumerate((((s[3]>0, p[0]>=0), (s[2], p[1])),
                                             ((s[4]>0, p[2]>=0), (r[3]>=0, p[3])))):
            mask = cfg.service[ch]
            if mask[t % len(mask)] != '1':
                continue
            collisions[ch] += int(all(valid))
            require(sum(fired) <= 1, 'double grant')
            for i in (0, 1):
                lost[ch][i] = lost[ch][i]+1 if valid[i] and not fired[i] else 0
                peak[ch][i] = max(peak[ch][i], lost[ch][i])
                require(lost[ch][i] <= 1, 'two missed opportunities')
        if r[0] or r[1]>=0 or r[3]>=0 or s[2] or p[1] or p[3] or t in info['delivered']:
            events.append([t, r[0], r[1], s[1] if s[2] else -1, p[0] if p[1] else -1,
                           r[3], r[5], p[2] if p[3] else -1])
    require(len(peer)==cfg.peer[1] and len(peer[-1])==4, 'peer incomplete')
    trace_end = max(info['delivered'][-1], max(row[5] for row in rows))+1
    require(info['joint']==max(info['publish'], trace_end, peer[-1][-1]+1), 'drain')
    return dict(matrix=info['publish'], trace=trace_end, peer=peer[-1][-1]+1,
                finish=info['joint'], reads=len(rows), peak=peak, collisions=collisions,
                events=events, delivered=info['delivered'])


def compare(base, traffic=(12, 8, 5, 0)):
    runs = []
    for policy in ('fixed', 'rr'):
        cfg = replace(base, peer=(policy, *traffic))
        j, s = measure(chain(), cfg)
        require(wire(j)==bytes.fromhex('82 00 10 01 '*3+'82 00 10 81'), 'wrong bytes')
        runs.append(summarize(j, s, cfg))
    return runs


def sweep():
    output = {}
    for name, base in CASES.items():
        delta = []
        for a, b, start in product(range(4), range(3), range(8,16)):
            cfg = replace(base, service=(pulse(4,a), pulse(3,b)))
            x,y = compare(cfg, (12,start,5,0))
            delta.append(y['finish']-x['finish'])
        group = [sum(d<0 for d in delta), delta.count(0), sum(d>0 for d in delta),
                 min(delta), max(delta)]
        print(name, group, flush=True)
        output[name] = dict(results=group, runs=compare(base))
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--case', choices=CASES)
    options.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.case:
        print(json.dumps(compare(CASES[args.case]), indent=2))
    else:
        payload = 'const twoClients = ' + json.dumps(sweep(), separators=(',', ':')) + ';\n'
        if args.write:
            DATA.write_text(payload)
        require(DATA.read_text()==payload, 'stale arbitration snapshots')
