"""Predict sink bytes from a workload and replay paired C++ models."""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.sink_probes import EDITS, SETS, TINY, build, observe, workload
from verify.diagnose import require
from verify.issue_plan import Producer, decode, encode
from verify.peer_audit import integer
from verify.sink_probes import sample
from verify.trace_reader import pack
from verify.two_clients import predict

BINARY = ROOT/'build'/'sink-trigger'
DATA = ROOT/'examples'/'sink_trigger-data.js'
DISPLAY = 15


def words_for(shapes):
    return [pack(s, i == len(shapes)-1) for i, s in enumerate(shapes)]


def reference(args, opts, cfg):
    """No observed issue, reply, tag, byte or completion time enters this path."""
    plan = decode(['']*15 + encode(args, opts, cfg), integer)
    require(plan.bits == 8, 'byte sink required')
    a, b, depth, _ = args
    _, _, pairs, depths = opts['replace']
    shapes = [(len(x), len(y), len(y[0]), d)
              for (x, y), d in zip([(a,b), *pairs], [depth, *depths], strict=True)]
    require(len(shapes) == len(plan.installs), 'expected one installation per descriptor')
    payload = [v.to_bytes(4, 'little') for v in words_for(shapes)]
    producer = Producer(plan)
    issues = (producer.issue(t) for t in range(100000))
    for t, (_, _, reply, _, drained) in enumerate(predict(issues, cfg)):
        beat = [-1, 0, 0, 0]
        if producer.offer is not None:
            word, index = producer.offer
            fire = int(plan.ready[t % len(plan.ready)] == '1')
            beat = [index, payload[word][index], int(index == 3), fire]
        yield beat
        producer.retire(*reply)
        if drained and producer.done(t+1):
            return
    raise ValueError('reference timeout')


def trigger(rows, depth, binary=BINARY, *, flags=()):
    header = f'{len(rows)} {depth}\n'
    frame = header + ''.join('%d %d %d %d\n' % tuple(r) for r in rows)
    return json.loads(subprocess.check_output([binary, *flags], input=frame, text=True))


def batch(rows, depth):
    # Whole-frame oracle. Compare fields separately, including idle and hold.
    first = next((t for t, _, a, b in rows if a != b), -1)
    parity = next((t for t, _, a, b in rows if a//256 != b//256 or
                   (a%256).bit_count()%2 != (b%256).bit_count()%2), -1)
    prefix = rows[:first+1]
    anchor = next((row for row in reversed(prefix) if row[1]), None)
    return dict(first=first, parity=parity, anchor=anchor, window=prefix[-depth:])


def run_pair(source, shapes, cfg, binary, depth):
    expected = list(reference(*source[:2], cfg))
    _, good, bad = observe(source, words_for(shapes), cfg, binary)
    require(expected == good, 'schedule prediction failed')
    for beats in (good, bad):
        rows = [[t, int(t in cfg.resets), sample(a), sample(b)]
                for t, (a,b) in enumerate(zip(expected, beats, strict=True))]
        report = trigger(rows, depth)
        require(report == batch(rows, depth), 'trigger disagrees with batch capture')
        if depth == DISPLAY and report['first'] >= 0:
            for size in (4, 5):
                compact = trigger(rows, size)
                require(compact == batch(rows, size), 'short window disagrees with batch')
                visible = compact['window'] + ([compact['anchor']] if size == 4 else [])
                require(any(r and r[1] for r in visible) ==
                        (size == 4 or report['first']-cfg.resets[0] < size),
                        'unexpected reset visibility')
    return report, len(expected)


def sweep(folder, case=None, depth=DISPLAY):
    hits = []
    counts = Counter()
    for fault in EDITS:
        if case and fault != case[1]:
            continue
        binary = build(folder, fault)
        for group, shapes in SETS.items():
            if case and group != case[0]:
                continue
            source = workload(shapes)
            base = replace(TINY, words=8, sink_bits=8, keep_head=fault!='carry', ready='1011')
            for edge in range(len(list(reference(*source[:2], base)))):
                if case and str(edge) != case[2]:
                    continue
                cfg = replace(base, resets=(edge,))
                report, n = run_pair(source, shapes, cfg, binary, depth)
                if case:
                    return dict(case=case, edges=n, **report)
                require(n == 92, 'capture length changed')
                counts['pairs'] += 1
                if report['first'] < 0:
                    continue
                counts[fault] += 1
                counts['miss'] += int(report['parity'] < 0)
                first = report['first']
                require(edge <= first < edge+depth, 'expand the example window')
                # Before the trigger both samples coincide. Store that prefix once.
                hits.append(dict(group=group, fault=fault, reset=edge, first=first,
                                 parity=report['parity'], actual=report['window'][-1][3],
                                 expected=[r[2] for r in report['window']]))
    if case:
        raise ValueError('unknown case')
    print(dict(counts), sorted(Counter(h['first']-h['reset']+1 for h in hits).items()))
    require(counts == dict(pairs=552, restart=64, mux=64, carry=64, miss=21),
            'unexpected sweep result')
    return dict(pairs=counts['pairs'], hits=hits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--case', nargs=3, metavar=('SET','FAULT','EDGE'))
    mode.add_argument('--write', action='store_true')
    parser.add_argument('--depth', type=int, default=DISPLAY)
    args = parser.parse_args()
    if not 1 <= args.depth <= 64 or (not args.case and args.depth != DISPLAY):
        parser.error('use --depth 1..64 with --case')
    with TemporaryDirectory() as folder:
        result = sweep(folder, args.case, args.depth)
    if args.case:
        print(json.dumps(result, indent=2))
        return
    js = 'const sinkTrigger = ' + json.dumps(result, separators=(',',':')) + ';\n'
    if args.write:
        DATA.write_text(js)
    require(DATA.read_text() == js, 'stale trigger examples')


if __name__ == '__main__':
    main()
