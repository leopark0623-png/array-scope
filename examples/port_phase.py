"""Sweep request and return phase without changing the number of grants."""
import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.keep_slots import LOSS, pair
from verify.port_phase import transactions

DATA = ROOT / 'examples' / 'port_phase-data.js'
TIMINGS = ((12, 103), (12, 12), (103, 103))


def pulse(period, phase):
    if not 0 <= phase < period:
        raise ValueError('phase outside period')
    return '0'*phase + '1' + '0'*(period-phase-1)


def compare(a, b, timing=TIMINGS[0]):
    cfg = replace(LOSS, first=timing[0], retry=timing[1], service=(pulse(8,a), pulse(5,b)))
    return [dict(**transactions(j, cfg), finish=s['joint'], publish=s['publish'],
                 delivered=s['delivered']) for j, s, _ in pair(cfg)]


def study():
    groups = []
    for timing in TIMINGS:
        cases = [compare(a, b, timing) for b, a in product(range(5), range(8))]
        diff = [y['finish']-x['finish'] for x, y in cases]
        print(timing, 'faster', sum(d<0 for d in diff), 'tied', diff.count(0),
              'slower', sum(d>0 for d in diff), 'range', min(diff), max(diff))
        groups.append(dict(timing=timing, cases=cases))
    return dict(resets=LOSS.resets, groups=groups)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--phase', nargs=2, type=int, metavar=('REQUEST', 'RETURN'))
    args = parser.parse_args()
    if args.phase:
        print(json.dumps(compare(*args.phase), indent=2))
    else:
        payload = 'const portPhase = ' + json.dumps(study(), separators=(',', ':')) + ';\n'
        if args.write:
            DATA.write_text(payload)
        if DATA.read_text() != payload:
            raise ValueError('stale phase data')
