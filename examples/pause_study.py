"""Finite-horizon paired bounds and direct C++ replays for the reset case."""
import argparse
import csv
from dataclasses import replace
import io
import json
from pathlib import Path
import subprocess
from collections import Counter
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from examples.preview_study import GRID, worlds
from examples.window_study import execute, transfers
from verify.edges import require
from verify.pause import screen, search

LENGTH = 24
CAPS = (0, 1, 2, 3, 4, 8, 24)
CUT = GRID[44][0][1]


def phases():
    base = worlds(44)[0]
    for pattern in GRID[44][1]:
        for phase in range(len(pattern)):
            rotation = pattern[phase:] + pattern[:phase]
            flight = tuple(1 if i < base.begin else rotation[(i-base.begin) % len(rotation)]
                           for i in range(64))
            yield ''.join(map(str, rotation)), replace(base, flight=flight, ready='1'*64)


def apply(job, mask):
    require(len(mask) <= LENGTH and not set(mask)-set('01'), 'bad READY word')
    return replace(job, ready=('1'*(job.begin+1)+mask).ljust(64, '1'))


def replay(binary, job, mask):
    j = apply(job, mask)
    runs = [execute(binary, j, CUT, w, {}) for w in (None, 0)]
    times = [r['cycles'] for r in runs]
    events = [transfers(binary, j, CUT, r['holds']) for r in runs]
    return dict(mask=mask, times=times, events=events)


def compare_counts(lines, bounds):
    """Bin independent C++ runs by cap, preserving both cycle counts."""
    tables = {k: Counter() for k in bounds}
    for line in lines:
        burst, a, b, count = map(int, line.split())
        require(0 <= burst <= max(bounds) and count > 0, 'invalid replay counts')
        for cap, table in tables.items():
            if burst <= cap:
                table[a, b] += count
    for k, table in tables.items():
        require(dict(table) == bounds[k].joint, f'C++ joint counts differ at cap {k}')


def audit(binary, pattern, job, full=False, length=LENGTH):
    command = [binary.with_name('pause'), pattern, str(length)]
    caps = [k for k in CAPS if k <= length and (full or k <= 1)]
    if full:
        command.append('--full')
        if length not in caps:
            caps.append(length)
    lines = subprocess.check_output(command, text=True).splitlines()
    compare_counts(lines, {k: search(job, length, k) for k in caps})


def row(binary, pattern, job, cap):
    bound = search(job, LENGTH, cap)
    hist = bound.histogram
    ids = [max(hist), min(hist)]
    failures = [d for d in hist if d > 2]
    if failures:
        ids.append(min(failures, key=lambda d: (bound.witnesses[d].count('0'), -d)))
    cases = []
    for delta in ids:
        case = replay(binary, job, bound.witnesses[delta])
        a, b = case['times']
        require(b-a == delta and (a, b) in bound.joint, 'wrong C++ witness')
        cases.append(case)
    return dict(phase=pattern, cap=cap, hist=hist, peak=bound.peak,
                slowest=bound.slowest, cases=cases)


def screens(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow('cap known enabled_phases improved tied slower saved_cycles'.split())
    for cap in CAPS:
        tables = {r['phase']: r['hist'] for r in rows if r['cap'] == cap}
        require(set(tables) == set(dict(phases())), 'incomplete phase set')
        for known in range(4):
            enabled = screen(tables, known)
            hist = Counter()
            for phase, counts in tables.items():
                if phase in enabled:
                    hist.update(counts)
                else:
                    hist[0] += sum(counts.values())
            require(max(hist) <= 0, 'screen admitted loss')
            writer.writerow([cap, known, '|'.join(enabled), sum(hist.values())-hist[0],
                             hist[0], 0, -sum(d*n for d, n in hist.items())])
    return out.getvalue()


def outputs(binary):
    rows = []
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(('phase cap masks peak_states max_immediate max_pause min_delta max_delta '
                     'worst_count worst_ready worst_immediate worst_pause over_two min_drops').split())
    for pattern, job in phases():
        for cap in CAPS:
            record = row(binary, pattern, job, cap)
            rows.append(record)
            hist, cases = record['hist'], record['cases']
            worst = cases[0]
            writer.writerow([pattern, cap, sum(hist.values()), record['peak'], *record['slowest'],
                             min(hist), max(hist), hist[max(hist)], worst['mask'], *worst['times'],
                             sum(n for d, n in hist.items() if d > 2),
                             cases[2]['mask'].count('0') if len(cases) == 3 else ''])
    yield 'pause.csv', out.getvalue()
    yield 'pause_screen.csv', screens(rows)
    template = (HERE/'pause.template').read_text()
    yield '../pause.html', template.replace('@DATA@', json.dumps(rows, separators=(',', ':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true')
    group.add_argument('--audit', choices=['isolated', 'full'])
    group.add_argument('--replay', nargs=2, metavar=('PHASE', 'READY'))
    args = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    if args.audit:
        for pattern, job in phases():
            audit(binary, pattern, job, args.audit == 'full')
            print('Verified joint C++ counts', pattern, args.audit, flush=True)
    elif args.replay:
        pattern, mask = args.replay
        if pattern not in dict(phases()) or len(mask) != LENGTH or set(mask)-set('01'):
            parser.error('expected one of the six phases and a 24-bit READY mask')
        print(json.dumps(replay(binary, dict(phases())[pattern], mask)))
    else:
        for name, payload in outputs(binary):
            if args.check:
                require((HERE/name).read_bytes() == payload.encode(), name+' differs')
                print('Verified', name)
            else:
                (HERE/name).write_bytes(payload.encode())
