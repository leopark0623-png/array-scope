"""Compare synchronous replay with a trace sink that never rolls back."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.trace_budget import Capture, chain, measure, require

DATA = ROOT / 'examples' / 'keep_head-data.js'
SINGLE = Capture(1, 0, 12, 64, '00000001', (55,), sink_bits=8)
BURST = Capture(2, 1, 18, 79, '001', (68, 134, 148), sink_bits=8)
PRESETS = {
    'last': SINGLE,
    'stall': replace(SINGLE, resets=(25, 26, 27, 28)),
    'return': replace(SINGLE, resets=(23,)),
    'burst': BURST,
}


def pair(cfg):
    source = chain()
    runs = [measure(source, replace(cfg, keep_head=k)) for k in (False, True)]
    first = cfg.resets[0] if cfg.resets else None
    for key in ('coupled', 'beats'):
        require(runs[0][0][key][:first] == runs[1][0][key][:first], 'different prefix')
    return runs


def wire(job):
    size = job['sink_bits']//8
    return b''.join(b[1].to_bytes(size, 'little') for b in job['beats'] if b[3])


def describe(job, info):
    # Keep only valid intervals. Each entry covers [first, last] inclusively.
    spans = []
    for t, (r, b) in enumerate(zip(job['coupled'], job['beats'], strict=True)):
        if b[0] < 0:
            continue
        part = [r[6], b[0], b[1]]
        if spans and spans[-1][1] == t-1 and not spans[-1][2] and spans[-1][3:] == part:
            spans[-1][1:3] = [t, b[3]]
        else:
            spans.append([t, t, b[3], *part])
    return dict(joint=info['joint'], publish=info['publish'], issues=info['issues'],
                delivered=info['delivered'], stale=info['stale'], spans=spans,
                raw=wire(job).hex(' '))


def demo(cfg):
    return dict(resets=cfg.resets, period=len(cfg.ready),
                runs=[describe(*r) for r in pair(cfg)])


def sweep():
    groups = {}
    for name, base, start in [('single', SINGLE, 12), ('burst', BURST, 135)]:
        counts = []
        for width in (8, 16, 32):
            delta, extra, dropped = [], 0, 0
            for t in range(start, start+101):
                cfg = replace(base, resets=(*base.resets[:-1], t), sink_bits=width)
                (a, x), (b, y) = pair(cfg)
                require(len(wire(b)) == 16, 'duplicate or missing data')
                excess = len(wire(a))-16
                require(0 <= excess <= len(cfg.resets)*(4-width//8), 'unexpected replay size')
                extra += int(excess > 0)
                dropped += excess
                delta.append(y['joint']-x['joint'])
            counts.append([width, sum(x < 0 for x in delta), delta.count(0),
                           sum(x > 0 for x in delta), min(delta), max(delta), extra, dropped])
        groups[name] = counts
        print(name, counts, flush=True)
    return dict(groups=groups, cases={name: demo(cfg) for name, cfg in PRESETS.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write', action='store_true')
    group.add_argument('--case', choices=PRESETS)
    args = parser.parse_args()
    if args.case:
        print(json.dumps(demo(PRESETS[args.case]), indent=2))
    else:
        text = 'const keepHeadStudy = ' + json.dumps(sweep(), separators=(',', ':')) + ';\n'
        if args.write:
            DATA.write_text(text)
        require(DATA.read_text() == text, 'stale receiver study')
