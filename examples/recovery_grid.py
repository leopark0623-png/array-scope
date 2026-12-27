"""Compare recovery resources over every pair of reset edges in a fixed window."""
from argparse import ArgumentParser
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.coupled import SHAPES, workload
from examples.reset_depth import check
from verify.coupled import Capture, measure
from verify.diagnose import require
from verify.reset_depth import predict
from verify.trace_reader import pack

BINARY = ROOT/'build/recovery-grid'
DATA = ROOT/'examples/grid_recovery-data.js'
LOCAL = tuple(range(5,55,7))
EARLY = tuple(combinations(range(92),2))
PAIRS = EARLY + tuple(product(range(92),range(92,127)))
SCHEDULES = ((),) + tuple((i,) for i in range(92)) + PAIRS
MODES = ('Flush','Head','Both')


def config(ids, mode, resets):
    if type(ids) is not int or not 2 <= ids <= 4 or mode not in MODES:
        raise ValueError('invalid recovery design')
    return Capture(6, 0, 12, 32, '01000', resets, reader_tags=ids, sink_bits=32,
                   service=('101','0011'), keep_head=mode != 'Flush', keep_slots=mode == 'Both')


def stream(run):
    # Sort only event dates, breaking ties by handshake order.
    events = ([(t,0,f'D {t}') for t in run.deliveries]
              + [(t,1,f'R {t} {s} {i} {old}') for t,s,i,old in run.replies]
              + [(t,2,f'W {t}') for t in run.writes]
              + [(t,3,f'I {t} {s} {i}') for t,s,i in run.issues]
              + [(t,4,f'G {t}') for t in run.grants])
    return ' '.join(e[2] for e in sorted(events)) + f' {run.publish} {run.joint}'


def baseline():
    src = workload()
    base = src[2]
    require(base['cycles'] == 92 and base['c'] == [29,71,111,-81,-45,-12], 'baseline')
    installs = [(r[0],tuple(r[8:])) for r in base['descriptor_state']
                if base['events'][r[0]][0] == 'I']
    require(installs == list(zip(LOCAL,SHAPES,strict=True)), 'installation stream')
    return src


def replay(src, cfg):
    job = measure(*src, cfg)
    run = predict(LOCAL, 92, cfg)
    check(job, cfg, run)
    # Count physical ownership before the reset, including stale requests.
    before = []
    for edge in cfg.resets:
        if edge >= run.joint:
            before.append((edge, 'finished', 'finished'))
            continue
        busy = sum(t < edge for t,_,_ in run.issues) - sum(t < edge for t,_,_,_ in run.replies)
        stored = job['coupled'][edge-1][9] if edge else 0
        before.append((edge, stored, busy))
    return run, before


def sweep():
    src = baseline()
    words = [pack(shape,i==7) for i,shape in enumerate(SHAPES)]
    batch = subprocess.run([BINARY],input=' '.join(map(str,words)),text=True,
                           stdout=subprocess.PIPE,check=True)
    lines = iter(batch.stdout.splitlines())
    rows = []
    checked = 0
    for ids, mode in product((2,3,4), MODES):
        clocks = []
        for resets in SCHEDULES:
            cfg = config(ids, mode, resets)
            run = predict(LOCAL, 92, cfg)
            require(next(lines,None) == stream(run), f'event mismatch {cfg}')
            clocks.append(run.joint)
        # Check integration for every single reset, the first worst pair
        # and common witnesses of occupied slots and busy IDs.
        pairs = clocks[93:]
        require(clocks[0] == 92 and max(clocks[1:93]) <= 127, 'extend the reset domain')
        early = pairs[:len(EARLY)]
        worst = PAIRS[pairs.index(max(pairs))]
        witnesses = {worst, EARLY[early.index(max(early))], (51,90), (57,72),
                     (18,51), (51,111), (63,98), (91,126)}
        for resets in sorted(set(SCHEDULES[:93]) | witnesses):
            run,_ = replay(src, config(ids, mode, resets))
            require(run.joint == clocks[SCHEDULES.index(resets)], 'integration mismatch')
            checked += 1
        print(ids, mode, 'single', max(clocks[1:93]), 'early', max(early), 'full', max(pairs),
              'first worst', worst, 'misses at 147', sum(c>147 for c in early),
              'to',sum(c>147 for c in pairs))
        # Encode this workload's completion dates as 92 + 5 * symbol index.
        require(all(92<=c<=172 and (c-92)%5==0 for c in clocks), 'unexpected finish')
        times = ''.join('ABCDEFGHIJKLMNOPQ'[(c-92)//5] for c in clocks)
        rows.append(dict(ids=ids, mode=mode, times=times))
    require(next(lines,None) is None, 'extra C++ run')
    print(len(rows)*len(SCHEDULES),'reader checks and',checked,'full split-K checks')
    return rows


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--write',action='store_true')
    action.add_argument('--pair',nargs=2,type=int,metavar=('FIRST','SECOND'))
    args = parser.parse_args()
    if args.pair:
        if tuple(args.pair) not in PAIRS:
            parser.error('expected 0 <= FIRST <= 91 and FIRST < SECOND <= 126')
        source = baseline()
        for count, label in product((2,3,4), MODES):
            timing, state = replay(source, config(count,label,tuple(args.pair)))
            print(count, label, 'pre-reset (edge, stored, busy IDs)',state,
                  'publish',timing.publish,'joint',timing.joint,'issues',timing.issues)
    else:
        content = 'const recoveryGrid = '+json.dumps(sweep(),separators=(',',':'))+';\n'
        if args.write:
            DATA.write_text(content,encoding='utf8')
        require(DATA.read_text(encoding='utf8') == content, 'stale recovery grid')
