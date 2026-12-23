"""Reconcile a compact C++ listener with independent issue and reply strings."""
import argparse
import json
from collections import Counter
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.epoch_study import useful_mask
from examples.filter_study import JOBS, PHASES, csv_text, safe_mask
from verify.edges import require
from verify.epoch import decision
from verify.live import collisions, compact, enumerate_bus, traces


def batch(binary, cases, faults=False):
    data = ''.join(f'{PHASES[i]} {w}\n' for i, w, *_ in cases)
    cmd = [binary.with_name('live')] + (['--faults'] if faults else [])
    lines = subprocess.check_output(cmd, input=data, text=True,
                                    timeout=120).splitlines()
    for row, (i, word, raw, mask) in zip(lines, cases, strict=True):
        cycles, actual, beats = row.split()
        expected = '0000010'+compact(raw)+'00'
        require((int(cycles), int(actual), beats) == (len(expected), mask, expected),
                f'mismatch for {PHASES[i]} {word} at {row}')


def audit(binary, width, faults=False):
    masks, samples = enumerate_bus(JOBS, width)
    ready = Counter()
    classes = {}
    cases = []
    for i, job in enumerate(JOBS):
        for issue, raw, word, weight in traces(job, width):
            mask = masks[issue, raw]
            encoded = compact(raw)
            require(classes.setdefault(encoded, mask) == mask, 'lossy projection')
            cases.append((i, word, raw, mask))
            if len(cases) == 1024:
                batch(binary, cases, faults)
                cases.clear()
            ready[i, 'words'] += weight
            ready[i, 'cases'] += 1
            ready[i, 'clocks'] += len(raw)+9
            ready[i, 'held'] += '1' in raw or '2' in raw
            ready[i, 'overlap'] += any(x != '0' and y != '0' for x, y in zip(issue, raw))
    if cases:
        batch(binary, cases, faults)
    rows = [[p, *(ready[i, k] for k in ('words', 'cases', 'clocks', 'held', 'overlap'))]
            for i, p in enumerate(PHASES)]
    return masks, samples, rows, len(classes)


def outputs(binary):
    masks, samples, rows, count = audit(binary, 24)
    useful, safe = useful_mask(), safe_mask()

    def pause(mask):
        return decision(mask, useful, safe) == 'P'

    inverse = {v: k for k, v in samples.items()}
    pairs = []
    for code, bits, a, b in collisions(masks, samples, pause):
        pair = [format(code, '05b')[::-1], bits]
        for sample in (a, b):
            i, w = sample
            key = inverse[sample]
            pair.extend([PHASES[i], w, key[1], int(pause(masks[key]))])
        pairs.append(pair)
    template = (ROOT/"examples/live.template").read_text()
    yield "../live.html", template.replace("@DATA@", json.dumps(pairs, separators=(",", ":")))
    yield 'live_coverage.csv', csv_text('phase words runs clocks held_runs overlap_runs', rows)
    yield 'live_width.csv', csv_text('encoder shared phase_a ready_a raw_a pause_a '
                                     'phase_b ready_b raw_b pause_b', pairs)
    yield 'live_totals.csv', csv_text('histories encoded masks runs clocks', [
        [len(masks), count, len(set(masks.values())), sum(r[2] for r in rows),
         sum(r[3] for r in rows)]])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--faults', action='store_true')
    args = parser.parse_args()
    if args.faults:
        rows = audit(ROOT/'build/arrayscope', 24, True)[2]
        print('Rejected', 2*sum(r[3] for r in rows), 'single-bit substitutions')
        raise SystemExit(0)
    for name, value in outputs(ROOT/'build/arrayscope'):
        path = ROOT/'examples'/name
        if args.check:
            require(path.read_bytes() == value.encode(), name+' differs')
            print('Verified', name)
        else:
            path.write_bytes(value.encode())
