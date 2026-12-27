"""Replay every direct ring depth for a reader reset at each producer edge."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.coupled import workload
from verify.coupled import Capture, measure
from verify.diagnose import require
from verify.reset_depth import feasible, predict, required_words
from verify.trace_budget import account

DATA = ROOT/'examples/depth_reset-data.js'


def check(job, cfg, expected):
    obs = account(job, cfg)
    require(tuple(obs['accepted']) == tuple(obs['appended']) == expected.writes, 'writes')
    require(tuple(map(tuple, obs['issues'])) == expected.issues, 'issues')
    grants = (tuple(t for t,r in enumerate(job['service']) if r[2]) if cfg.service
              else tuple(t for t,_,_ in obs['issues']))
    require(grants == expected.grants, 'grants')
    replies = tuple((t,*r[3:6]) for t,r in enumerate(job['coupled']) if r[3] >= 0)
    require(replies == expected.replies, 'replies')
    require(tuple(obs['delivered']) == expected.deliveries, 'deliveries')
    for key in ('holds', 'publish', 'joint'):
        require(obs[key] == getattr(expected, key), key)


def sweep():
    src = workload()
    base = src[2]
    local = [i for i,e in enumerate(base['events']) if e[0] == 'I']
    require(local == list(range(5, 55, 7)) and base['cycles'] == 92
            and base['c'] == [29,71,111,-81,-45,-12], 'baseline')
    rows = []
    for service in (None, ('101','0011')):
        for retry in (1, 32):
            cases = []
            for edge in range(-1, base['cycles']):
                cfg = Capture(1, 0, 12, retry, '01000', () if edge < 0 else (edge,),
                              sink_bits=32, service=service)
                floor_words = required_words(local, base["cycles"], cfg)
                runs = []
                for words in range(1, len(local)+1):
                    test = replace(cfg, words=words)
                    result = predict(local, base['cycles'], test)
                    check(measure(*src,test), test, result)
                    require((result.holds == 0) == (words >= floor_words), 'incorrect depth bound')
                    runs.append(result)
                if not service and retry == 32:
                    if edge == 57:
                        require(feasible(runs,100) == (2,), 'lost isolated solution')
                    if edge == 42:
                        require(feasible(runs,121) == (2,4,5,6,7,8), 'lost deadline hole')
                # First issue of the final record, stale ID returns and retries
                # distinguish a cancelled request from a discarded ready word.
                cases.append([[r.publish, r.joint, next(t for t,s,_ in r.issues if s == 7),
                               sum(x[3] for x in r.replies), len(r.issues)-len(local)]
                              for r in runs])
            floor = [next(i for i,r in enumerate(c,1) if r[0] == 92) for c in cases]
            worst = [max(c[i][1] for c in cases) for i in range(8)]
            slower = [e for e,c in enumerate(cases[1:]) if any(
                b[1] > a[1] for a,b in zip(c,c[1:]))]
            print(service, retry, 'no reset', floor[0], 'worst depth', max(floor),
                  'undersized', sum(n > floor[0] for n in floor), 'worst finish', worst,
                  'slower at', slower)
            rows.append(dict(service=service, retry=retry, cases=cases))
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    rows = sweep()
    content = 'const depthCases = '+json.dumps(rows, separators=(',', ':'))+';\n'
    if args.write:
        DATA.write_text(content, encoding='utf-8')
    require(DATA.read_text(encoding='utf-8') == content, 'stale reset depth data')
    print('Verified', sum(len(c) for r in rows for c in r['cases']), 'C++ replays')
