"""Trace the first skipped offset clear across two sink resets."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import combinations
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.sink_probes import build, RULE
from examples.sink_trigger import TINY, batch, reference, trigger, workload
from verify.coupled import measure
from verify.diagnose import require
from verify.sink_probes import sample
from verify.split_k import run

DATA = ROOT/'examples'/'reset_origin-data.js'
BASE = replace(TINY, words=8, sink_bits=8, ready='1011', keep_head=False)
MODES = {'latest': (4, ()), 'two': (3, ('--two',)), 'partial': (4, ('--partial',))}


def instrument(folder):
    # Internal witness is only a label for scoring, never a trigger input.
    return build(folder, 'witness', edits=[
        ('int offset=0;', 'int offset=0, origin=-1, stale=0;'),
        (RULE, '''if (reset && !keep_head && offset && origin<0) {
            origin=t;
            stale=offset/bits;
        }'''),
        ('if (report_waits)', r'''std::cout << ",\"origin\":" << origin << ",\"skipped_bytes\":" << stale;
        if (report_waits)''')])


def oracle(rows, mode):
    depth, _ = MODES[mode]
    result = batch(rows, depth)
    prefix = rows[:result['first']+1]
    resets = [r for r in prefix if r[1]]
    if mode == 'two':
        result['previous'] = resets[-2] if len(resets) > 1 else None
    if mode == 'partial':
        # Count accepted bytes between resets. No access to the last flag.
        result['anchor'] = None
        start = 0
        for event in resets:
            count = sum(r[2] >> 12 for r in prefix[start:event[0]])
            if count % 4:
                result['anchor'] = event
            start = event[0]
    return result


def capture(rows, mode):
    depth, flags = MODES[mode]
    actual = trigger(rows, depth, flags=flags)
    require(actual == oracle(rows, mode), f'{mode} capture differs from batch oracle')
    return actual


def replay(source, binary, resets, detail=False):
    cfg = replace(BASE, resets=resets)
    args, opts, baseline = source
    expected = list(reference(args, opts, cfg))
    clean = measure(*source, cfg)
    require(expected == clean['beats'], 'independent prediction failed')
    fault = run(*args, **opts, observe='data', binary=binary, capture=cfg.prefix(),
                service=cfg.service, peer=cfg.peer, sink_bits=8)
    require(clean['c'] == fault['c'] == baseline['c'], 'matrix changed')
    # After an incorrect handshake even completion times may differ.
    rows = [[t, int(t in resets), sample(a), sample(b)]
            for t,(a,b) in enumerate(zip(expected, fault['beats']))]
    first = next((t for t,_,a,b in rows if a != b), -1)
    origin, stale = fault['origin'], fault['skipped_bytes']
    reports = {}
    if first < 0:
        require(len(expected) == len(fault['beats']) and origin == -1 and stale == 0,
                f'unobserved offset or truncated stream {resets}')
    else:
        require(origin in resets and origin < first and 1 <= stale <= 3,
                f'bad witness {resets}')
        require(expected[first][0] == 0 and fault['beats'][first][0] == stale,
                'unexpected byte at divergence')
        reports = {mode: capture(rows, mode) for mode in MODES}
        require(reports['partial']['anchor'] == rows[origin], 'wrong partial reset')
        require(reports['latest']['anchor'] is not None, 'missing reset')
    if detail:
        return dict(resets=resets, origin=origin, stale=stale, first=first,
                    lengths=[len(expected), len(fault['beats'])], reports=reports,
                    trace=rows[max(0,origin-2):first+1] if first >= 0 else [])
    latest = reports['latest']['anchor'][0] if reports else -1
    return [first, origin, latest, stale]


def retained(report):
    anchors = [report.get(k) for k in ('anchor','previous')]
    return {row[0] for row in report['window'] + anchors if row is not None and row[1]}


def collect(source, binary):
    n = len(list(reference(*source[:2], BASE)))
    require(n == 92 and replay(source, binary, ()) == [-1,-1,-1,0], 'unexpected baseline')
    single = [replay(source, binary, (i,)) for i in range(n)]
    pairs = []
    stats = Counter()
    for a,b in combinations(range(n), 2):
        case = replay(source, binary, (a,b), True)
        first, origin, reports = case['first'], case['origin'], case['reports']
        latest = reports['latest']['anchor'][0] if reports else -1
        pairs.append([first, origin, latest, case['stale']])
        if first < 0:
            stats['masked'] += single[a][0] >= 0 or single[b][0] >= 0
            continue
        stats['visible'] += 1
        # Removing a leaves only b, and vice versa. Test failure existence,
        # allowing the mismatch edge to move.
        needed = {x for x,y in ((a,b),(b,a)) if single[y][0] < 0}
        stats['both_needed'] += len(needed) == 2
        stats['one_needed'] += len(needed) == 1
        for mode, report in reports.items():
            saved = retained(report)
            stats[mode+'_origin'] += origin in saved
            stats[mode+'_needed'] += bool(needed) and needed <= saved
    print(len(pairs), dict(stats))
    require(stats == dict(visible=2416, masked=246, both_needed=246, one_needed=1674,
                          latest_origin=2044, partial_origin=2416, two_origin=2416,
                          latest_needed=1494, partial_needed=1674, two_needed=1920),
            'reset retention totals changed')
    return dict(single=single, pairs=pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--case', type=int, nargs='+')
    args = parser.parse_args()
    source = workload()
    with TemporaryDirectory() as folder:
        binary = instrument(folder)
        if args.case:
            edges = tuple(args.case)
            if len(edges) not in (2,3) or edges != tuple(sorted(set(edges))) or not 0 <= edges[0] <= edges[-1] < 92:
                parser.error('expected two or three increasing edges in 0..91')
            print(json.dumps([replay(source, binary, subset, True)
                              for k in range(len(edges)+1) for subset in combinations(edges,k)]))
            return
        result = collect(source, binary)
    js = 'const resetOrigin = '+json.dumps(result, separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js)
    require(DATA.read_text() == js, 'stale reset data')


if __name__ == '__main__':
    main()
