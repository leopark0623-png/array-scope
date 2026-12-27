"""Find the shallowest trace ring that avoids producer holds across sink phases."""
import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.coupled import workload
from verify.coupled import Capture, measure
from verify.diagnose import require
from verify.trace_budget import account, minimum_words, schedule_records

DATA = ROOT/'examples/size_ring-data.js'
REQUESTS = ('101', '011', '110')
RETURNS = ('0011', '0110', '1100', '1001')
WIDTHS = (32, 16, 8)


def config(bits, stage, request, response, phase):
    return Capture(1, stage, 12, ready='0'*phase+'1'+'0'*(4-phase),
                   service=(request, response), sink_bits=bits)


def verify_depth(source, local, cfg, words):
    test = replace(cfg, words=words)
    job = measure(*source, test)
    evidence = account(job, test)
    dates = schedule_records(local, test)
    publish = source[2]['cycles'] + dates[-1].accept-local[-1]
    require(publish == evidence['publish'], 'unexpected publication')
    require(max(publish, dates[-1].deliver+1) == evidence['joint'], 'unexpected drain')
    return evidence


def sweep():
    source = workload()
    baseline = source[2]
    local = [i for i,e in enumerate(baseline['events']) if e[0] == 'I']
    require(local == list(range(5, 55, 7)) and baseline['cycles'] == 92, 'changed workload')
    records = []
    for bits, stage, req, ret in product(WIDTHS, (0, 1), REQUESTS, RETURNS):
        phases = []
        for phase in range(5):
            cfg = config(bits, stage, req, ret, phase)
            n = minimum_words(local, cfg)
            result = verify_depth(source, local, cfg, n)
            require(result['holds'] == 0, 'undersized ring')
            require(n > 1, 'expected a smaller comparison')
            small = verify_depth(source, local, cfg, n-1)
            require(small['holds'] > 0, 'depth was not minimal')
            phases.append(dict(words=n, finish=result['joint'], lost=small['holds'],
                               smallerFinish=small['joint']))
        records.append(dict(bits=bits, stage=stage, request=req, response=ret, phases=phases))
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    rows = sweep()
    content = 'const ringSizing = '+json.dumps(rows, separators=(',', ':'))+';\n'
    if args.write:
        DATA.write_text(content)
    require(DATA.read_text() == content, 'stale ring sizing data')
    ties = sum(p['finish'] == p['smallerFinish'] for r in rows for p in r['phases'])
    require(ties == 220, 'joint finish ties changed')
    print(ties, 'smaller rings stall without changing joint completion')
    for width in WIDTHS:
        group = [r for r in rows if r['bits'] == width and not r['stage']]
        print(width, 'bits, direct ring, worst depth over all phases',
              max(p['words'] for r in group for p in r['phases']))
    print(len(rows)*5, 'minimum depths and their smaller neighbors checked')
