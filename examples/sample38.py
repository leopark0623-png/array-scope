"""Certify a one-bit launch rule at a joint deadline of 149."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples import unknown_slip as model
from examples import phase_admission as driver
from examples.split_stall import baseline, holds, require, verify

PULSES = range(3, 39, 5)
DATA = ROOT / 'examples' / 'sample38.js'
PREFIX = 'const decisionCases = '


def fixed(audit=False):
    """Resolve only the phase-3 paths with a low sample at edge 38."""
    mode = '--fixed-audit' if audit else '--fixed-pulse'
    query = ''.join(f'41 3 {0 if audit else 8} {t}\n' for t in PULSES)
    lines = subprocess.check_output([model.BINARY, mode], text=True, input=query)
    rows = [list(map(int, line.split())) for line in lines.splitlines()]
    width = 11 if audit else 13
    require(all(len(row) == width and row[-3] > 0 for row in rows), 'bad fixed row')
    return dict(zip(PULSES, rows, strict=True))


def ready(phase, gap):
    if (type(phase) is not int or phase not in model.PHASES or
            (gap is not None and (type(gap) is not int or gap <= 0 or gap % 5 != phase))):
        raise ValueError('expected a phase and an optional positive scheduled edge')
    return ''.join('1' if t != gap and (t-int(gap is not None and gap < t)) % 5 == phase
                   else '0' for t in range(61))


def launches():
    # A gap after edge 60 has the same observed prefix as no gap.
    waves = [(p, t) for p in model.PHASES for t in [None, *range(p or 5, 61, 5)]]
    keys = [(a, p, t) for a in model.ARRIVALS for p, t in waves]
    query = ''.join(f'{a} {ready(p,t)}\n' for a, p, t in keys)
    out = subprocess.check_output([driver.BINARY, '--sample38'], text=True, input=query)
    return dict(zip(keys, map(int, out.split()), strict=True))


def certify(grid, early):
    # Most starts can use a bound over every delay. At the two special
    # starts only phase 3 needs a tighter conditional bound.
    observed = {}
    peaks = []
    for (a, p, t), s in launches().items():
        bit = ready(p, t)[38]
        require(a <= s and s in grid, 'invalid grant')
        require(observed.setdefault((a, bit), s) == s, 'extra information used')
        row = grid[s][p]
        j, end = row[0], row[6]
        if p == 3 and s == 39:
            require(bit == '1' and (t is None or t >= s), 'unexpected high branch')
            j, end = row[12], row[18]
        if p == 3 and s == 41 and a <= 39:
            require(bit == '0' and t in early, 'unexpected low branch')
            j, end = early[t][0], early[t][5]
        require(j <= 149 and end-a <= 52, 'deadline missed')
        peaks.append((j, end-a))
    return tuple(map(max, zip(*peaks)))


def run(src, start, onset, resets, mask, code):
    first, length, second = holds(code)
    return verify(src, start, 3, resets, mask, first, length, True, second, onset=onset)


def contrast(src):
    """Each workload keeps resets, read latencies and hold instructions fixed."""
    cases = []
    for name, resets, mask, code in [('Trace finish', (65, 80), 0, -1),
                                      ('Peer turnaround', (6, 74), 161, 23)]:
        for onset in (38, 68):
            for s in (39, 41):
                r = run(src, s, onset, resets, mask, code)
                cases.append(dict(name=name, onset=onset, **r))
    return cases


def encode(cases):
    return PREFIX + json.dumps(cases, indent=2) + ';\n'


def lower_bound(grid, src):
    """Arrival 34. Each rejection has a replayable counterexample."""
    starts = [s for s in grid if s >= 34]
    require(starts == [s for s in range(34, 95) if s % 3 != 1], 'missing start')
    for s in starts:
        if s <= 38:
            # Every earlier launch has an extension with the same ready
            # history through edge 37, even when launching at 35 or 36.
            r = model.replay(grid, s, 3, 'late-joint', src)
            require(r['onset'] > 38 and r['joint'] > 149, 'early launch escaped')
        elif s == 39:
            require(run(src, s, 38, (65, 80), 0, -1)['joint'] > 149, '39 escaped')
        else:
            # On the pulse-38 branch a single workload rules out budget 51.
            r = run(src, s, 38, (21, 23), 161, 23)
            require(r['peer'] >= 86, 'late launch escaped')
            # A controller missing the decisive sample can also be forced
            # to wait on the unchanged prefix, where it needs at least 54.
            r = model.replay(grid, s, 3, 'late-peer', src)
            require(r['peer'] >= 88, 'wrong-edge launch escaped')
    return len(starts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    g, source = model.load(), baseline()
    print('Arrival only', model.worst(model.plan(g, 149)))
    print('Sample 38 (joint, turnaround)', certify(g, fixed()))
    print('Arrival 34 candidate starts checked', lower_bound(g, source))
    cases = contrast(source)
    if args.write:
        DATA.write_text(encode(cases))
    else:
        require(encode(cases) == DATA.read_text(), 'stale demo')
    for case in cases:
        print(case['name'], 'slip', case['onset'], 'start', case['start'],
              'joint', case['joint'], 'peer clocks', case['peer']-34)
