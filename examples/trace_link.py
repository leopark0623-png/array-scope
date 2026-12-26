"""Sweep one reader reset across the same producer with three sink widths."""
import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.trace_budget import Capture, chain, measure, require

DATA = ROOT / 'examples' / 'trace_link-data.js'
WIDTHS = (32, 16, 8)
EDGES = (None, *range(12, 113))


def sample(cfg, source):
    job, summary = measure(source, cfg)
    moved = sum(b[3] for b in job['beats']) * cfg.sink_bits // 8
    wasted = moved - 4 * len(summary['delivered'])
    require(0 <= wasted <= 3 * len(cfg.resets), 'bad byte balance')
    return [summary['joint'], summary['publish'], summary['holds'], wasted]


def replay(cfg):
    source = chain()
    for width in WIDTHS:
        job, summary = measure(source, replace(cfg, sink_bits=width))
        transfers = [(t, row[6], beat[0], beat[1])
                     for t, (row, beat) in enumerate(zip(job['coupled'], job['beats'], strict=True))
                     if beat[3]]
        print(width, 'bits', summary)
        print('Accepted (clock, word, part, data)', transfers)


def sweep():
    source = chain()
    studies = []
    for words, first, period in product((1, 2), (12, 24), (1, 4, 8)):
        rows = []
        for edge in EDGES:
            resets = () if edge is None else (edge,)
            cfg = Capture(words, 0, first, 64, '0'*(period-1)+'1', resets)
            rows.append([sample(replace(cfg, sink_bits=w), source) for w in WIDTHS])
        delta = [r[2][0]-r[0][0] for r in rows]
        print(words, first, period, '8 vs 32', sum(x < 0 for x in delta),
              sum(x == 0 for x in delta), min(delta), EDGES[delta.index(min(delta))],
              max(delta), EDGES[delta.index(max(delta))], flush=True)
        studies.append(dict(words=words, first=first, period=period, rows=rows))
    return dict(edges=EDGES, widths=WIDTHS, studies=studies)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write', action='store_true')
    group.add_argument('--case', nargs=4, type=int, metavar=('WORDS','FIRST','PERIOD','RESET'))
    args = parser.parse_args()
    if args.case:
        words, first, period, edge = args.case
        if words not in (1, 2) or first not in (12, 24) or period not in (1, 4, 8) or edge not in (-1, *EDGES[1:]):
            parser.error('choose a grid input with -1 for no reset')
        replay(Capture(words, 0, first, 64, '0'*(period-1)+'1', () if edge == -1 else (edge,)))
    else:
        text = 'const traceLink = ' + json.dumps(sweep(), separators=(',', ':')) + ';\n'
        if args.write:
            DATA.write_text(text)
        require(DATA.read_text() == text, 'stale trace link data')
