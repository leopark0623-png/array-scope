"""Measure completed reply retention at fixed ring and response capacity."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.keep_head import BURST, chain, measure, require, wire
from verify.keep_slots import audit

DATA = ROOT / 'examples' / 'keep_slots-data.js'
BOTH = replace(BURST, first=6, ready='00000001', resets=tuple(range(74, 80)))
LOSS = replace(BURST, first=12, retry=103, ready='0'*13+'1', sink_bits=32,
               reader_tags=3, recovery='cooldown', resets=(57, 104, 163, 179, 196, 215))
CASES = {'gap': (BURST, 134), 'both': (BOTH, 79), 'loss': (LOSS, 216),
         'collision': (replace(BURST, resets=(68, 104)), 104)}


def pair(cfg):
    source = chain()
    runs = []
    for keep in (False, True):
        policy = replace(cfg, keep_head=True, keep_slots=keep)
        j, info = measure(source, policy)
        runs.append((j, info, audit(j, policy)))
    a, b = [r[0] for r in runs]
    require(wire(a) == wire(b) and len(wire(b)) == 16, 'receiver stream differs')
    first = cfg.resets[0] if cfg.resets else None
    for field in ('coupled', 'beats'):
        require(a[field][:first] == b[field][:first], 'different prefix')
    return runs


def demo(cfg, focus):
    return dict(resets=cfg.resets, bits=cfg.sink_bits, period=len(cfg.ready),
                first=cfg.first, retry=cfg.retry, ids=cfg.reader_tags, guard=cfg.recovery,
                focus=focus, runs=[dict(joint=s['joint'], publish=s['publish'],
                                       reads=len(s['issues']), events=changes)
                                  for j, s, changes in pair(cfg)])


def stress():
    rng = Random(154)
    for _ in range(512):
        yield replace(BURST, stage=rng.randint(0, 1), first=rng.randint(1, 45),
                      retry=rng.randint(2, 145), ready='0'*rng.randrange(1, 18)+'1',
                      resets=tuple(sorted(rng.sample(range(15, 232), rng.randint(2, 7)))),
                      reader_tags=rng.randint(2, 4),
                      recovery=rng.choice(['eager', 'head', 'spare', 'cooldown']),
                      sink_bits=rng.choice([8, 16, 32]))


def sweep():
    groups = {}
    for name, cases in [('gap', (replace(BURST, resets=(68, 134, t), sink_bits=w)
                                 for w in (8, 16, 32) for t in range(135, 236))),
                        ('loss', (replace(LOSS, resets=LOSS.resets[:-1]+(t,))
                                  for t in range(197, 269))),
                        ('stress', stress())]:
        delta = []
        for cfg in cases:
            (_, a, _), (_, b, _) = pair(cfg)
            delta.append(b['joint']-a['joint'])
        groups[name] = dict(faster=sum(x < 0 for x in delta), tied=delta.count(0),
                            slower=sum(x > 0 for x in delta), low=min(delta), high=max(delta))
        print(name, groups[name], flush=True)
    return dict(groups=groups, cases={name: demo(*args) for name, args in CASES.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write', action='store_true')
    group.add_argument('--case', choices=CASES)
    args = parser.parse_args()
    if args.case:
        print(json.dumps(demo(*CASES[args.case]), indent=2))
    else:
        text = 'const slotStudy = ' + json.dumps(sweep(), separators=(',', ':')) + ';\n'
        if args.write:
            DATA.write_text(text)
        require(DATA.read_text() == text, 'stale retention study')
