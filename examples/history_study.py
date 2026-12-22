"""Compare past handshakes with held offers across independent reset jobs."""
import argparse
from collections import Counter
import csv
from dataclasses import replace
from functools import lru_cache
import io
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from examples.pause_study import apply, phases
from examples.window_study import predict
from verify.edges import require
from verify.history import classify, pins, safe
from verify.pause import search

JOBS = dict(phases())
STRESS = '110100011100000000000000'


@lru_cache(None)
def outcome(phase, mask, pause=False):
    job = JOBS.get(phase)
    if job is None:
        job = extra_job(phase)
    log, _, cycles = predict(apply(job, mask), 0 if pause else None)
    return pins(log), cycles


def extra_job(phase):
    require(len(phase) == 3 and not set(phase)-set('124'), 'bad phase')
    flight = tuple(1 if t < 7 else int(phase[(t-7) % 3]) for t in range(64))
    return replace(JOBS['412'], flight=flight)


def expanded():
    for phase in map(''.join, product('124', repeat=3)):
        bound = search(extra_job(phase), 24, 24)
        worst = max(bound.histogram)
        yield phase, worst, bound.witnesses[worst]


def aliases(binary):
    # Deliberately violate the six-phase assumption, then withdraw trust.
    traces = {}
    for phase, worst, mask in expanded():
        for bits in words(3):
            traces[phase, bits] = outcome(phase, bits)[0], worst <= 0
        if phase in JOBS:
            continue
        eligible = []
        for mode in 'RV':
            count = 0
            cases = [(phase, bits, phase, mask, trust)
                     for bits, trust in product(words(3), (True, False))]
            for case, line in zip(cases, run(binary, mode, cases), strict=True):
                (take, ready, valid), _ = traces[phase, case[1]]
                match = (take == 0 and ready & 1) if mode == 'R' else not (valid & 5)
                use = bool(case[-1] and match)
                count += int(use)
                require(compare(line, *case[:4], use) == worst*use, 'alias mismatch')
            eligible.append(count)
        yield [phase, *eligible, worst, mask, outcome(phase, mask)[1], outcome(phase, mask, True)[1]]
    for mode in 'TRV':
        require(not classify(traces, mode)[-1][1], 'unexpected robust subset')


def histories():
    return {(p, bits): (outcome(p, bits)[0], safe(job))
            for p, job in JOBS.items() for bits in words(3)}


def words(width):
    return [format(n, f'0{width}b') for n in range(1 << width)]


def run(binary, mode, pairs):
    raw = ''.join(f'{mode} 0{old}{bits} {int(reuse)}{new}{mask}\n'
                  for old, bits, new, mask, reuse in pairs)
    return subprocess.check_output([binary.with_name('history')], input=raw,
                                   text=True, timeout=90).splitlines()


def compare(line, old, bits, new, mask, pause):
    a, first = outcome(old, bits)
    _, baseline = outcome(new, mask)
    active, controlled = outcome(new, mask, pause)
    expected = [0, a[1], a[0], a[2], first, first,
                int(pause), active[1], active[0], active[2], baseline, controlled]
    require(list(map(int, line.split())) == expected,
            f'pin or cycle mismatch for {old} {bits} {new} {mask}')
    return controlled-baseline


def sweep(binary, mode, enabled, width=8):
    counts = {name: Counter() for name in ('stable', 'unannounced', 'invalidated')}
    for old in JOBS:
        pairs = [(old, bits, new, mask, reuse)
                 for bits, new, mask in product(words(3), JOBS, words(width))
                 for reuse in ((True,) if old == new else (True, False))]
        for args, line in zip(pairs, run(binary, mode, pairs), strict=True):
            _, bits, new, mask, reuse = args
            pause = reuse and (old, bits) in enabled
            delta = compare(line, *args[:4], pause)
            group = 'stable' if old == new else 'unannounced' if reuse else 'invalidated'
            counts[group][delta] += 1
    return counts


def csv_text(columns, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(columns.split())
    writer.writerows(rows)
    return out.getvalue()


def outputs(binary):
    traces = histories()
    screen = {m: classify(traces, m) for m in 'TRV'}
    frontier, report = [], []
    for mode, results in screen.items():
        for taps, enabled in results:
            names = ['TRV'[c]+str(8+t) for c, t in taps]
            frontier.append([mode, len(taps), '|'.join(names), len(enabled)])
    yield 'history_taps.csv', csv_text('mode sample_count one_best_subset enabled', frontier)
    for mode in 'RV':
        enabled = screen[mode][-1][1]
        for group, counts in sweep(binary, mode, enabled).items():
            total = sum(counts.values())
            better = sum(n for d, n in counts.items() if d < 0)
            worse = total-better-counts[0]
            require(group == 'unannounced' or worse == 0, 'unexpected loss')
            report.append([mode, group, total, better, counts[0], worse,
                           min(counts), max(counts), sum(d*n for d, n in counts.items())])
        # A separate long stall reaches the previously established bound.
        pairs = [('412', '111', '241', STRESS, reuse) for reuse in (True, False)]
        for case, line in zip(pairs, run(binary, mode, pairs), strict=True):
            require(compare(line, *case[:4], case[-1]) == 17*case[-1], 'bad stress replay')
    yield 'history.csv', csv_text('mode continuity pairs improved tied slower best worst net_delta', report)
    yield 'history_aliases.csv', csv_text('phase matches_r matches_v worst mask immediate paused', aliases(binary))
    rows = [[*key, *bits, int(ok), *[int(key in screen[m][-1][1]) for m in 'RV']]
            for key, (bits, ok) in traces.items()]
    yield 'history_pins.csv', csv_text('phase word take ready valid safe use_r use_v', rows)
    times = {p: [[outcome(p, mask, w)[1] for w in (False, True)]
                 for mask in words(8)+[STRESS]] for p in JOBS}
    data = dict(rows=rows, times=times, stress=STRESS, stable=[r for r in report if r[1] == "stable"])
    page = (HERE/'history.template').read_text()
    yield '../history.html', page.replace('@DATA@', json.dumps(data, separators=(',', ':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for name, text in outputs(ROOT/'build/arrayscope'):
        if args.check:
            require((HERE/name).read_bytes() == text.encode(), name+' differs')
            print('Verified', name)
        else:
            (HERE/name).write_bytes(text.encode())
