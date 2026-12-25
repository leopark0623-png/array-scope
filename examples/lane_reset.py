"""Replay cancellation of a held spill grant on a shared response lane."""
import argparse
from collections import Counter
import csv
import io
from itertools import product
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.return_lane import checked
from verify.return_lane import audit
from verify.split_k import compare, run

CASE = ([[2, -3, 4]], [[7], [5], [-2]], 1, 26)
CSV = ROOT / 'examples/lane-reset.csv'
DATA = ROOT / 'examples/lane-reset.js'


def options(mask='010', panel=1, spill=1, reset=-1):
    return dict(refill='dual', queue=(2, (panel,), mask),
                posted=('retain', 1, (spill,), mask), lane='rr', reset=reset)


def good(opts):
    j = checked(CASE, **opts)
    if j['c'] != [-9] or j['scratch'] != 26:
        raise ValueError('unexpected dot or scratch usage')
    return j


def build(folder):
    """Omit the selection clear on reset in an isolated negative control."""
    src = Path(folder) / 'src'
    src.mkdir()
    for name in ('split_k.cpp', 'posted.hpp', 'panel_queue.hpp', 'model.hpp',
                 'residue22.hpp', 'spill_port.hpp', 'tagged_fetch.hpp'):
        shutil.copyfile(ROOT / 'src' / name, src / name)
    header = src / 'posted.hpp'
    code = header.read_text()
    site = 'held=Owner::idle;\n        if (rotate) priority=Owner::panel;'
    if code.count(site) != 1:
        raise ValueError('expected one cancellation site')
    header.write_text(code.replace(site, 'if (rotate) priority=Owner::panel;'))
    binary = src / 'sticky'
    subprocess.run([*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++17',
                    '-DARRAYSCOPE_RESIDUE22', src/'split_k.cpp', '-o', binary], check=True)
    return binary


def reject(check, reason):
    try:
        check()
    except ValueError as error:
        if str(error).startswith(reason):
            return
        raise
    raise ValueError('missed fault at '+reason)


def fault(binary, opts, reference):
    bad = run(*CASE, binary=binary, **opts)
    edge = opts['reset']
    diff = next((a[0] for a, b in zip(reference['lane'], bad['lane']) if a != b), None)
    if diff != edge+1 or reference['events'][:diff] != bad['events'][:diff]:
        raise ValueError('unexpected divergence')
    reject(lambda: audit(bad, opts['queue'], opts['posted'], 'rr'),
           f'clock {diff} wrong round-robin selection')
    return bad


def view(j):
    rows = {t:(p, s, owner, fire) for t,p,s,owner,fire in j['lane']}
    return dict(cycles=j['cycles'], dot=j['c'][0],
                rows=[[j['events'][t][0], *rows.get(t, (-1,-1,-1,0))]
                      for t in range(14, 25)])


def demo(binary):
    results = {}
    for x in (-1, 15, 16, 17):
        opts = options(reset=x)
        j = good(opts)
        if x in (15, 16):
            bad = fault(binary, opts, j)
        else:
            bad = run(*CASE, binary=binary, **opts)
            compare(bad, j)
        if x == 16:
            reject(lambda: compare(bad, j), 'clock 19 got')
            if (j['cycles'], bad['cycles'], bad['c'], j['returns'][0][0],
                    bad['returns'][0][0]) != (58, 58, [-9], 22, 19):
                raise ValueError('changed cancellation witness')
        results[x] = [view(j), view(bad)]
    return 'const laneResets = '+json.dumps(results, separators=(',', ':'))+';\n'


def sweep(binary, observe=None):
    """Enumerate every single-opening mask of length two through five."""
    counts = Counter()
    first = None
    for period in range(2, 6):
        earliest = []
        for phase, p, s in product(range(period), range(1, 5), range(1, 17)):
            mask = '0'*phase + '1' + '0'*(period-phase-1)
            base = good(options(mask, p, s))
            counts['base'] += 1
            # First contested spill acceptance after a stalled spill offer.
            rows = {r[0]:r[1:] for r in base['lane']}
            edge = next((t for t,(panel,spill,owner,fire) in rows.items()
                         if min(panel,spill) >= 0 and owner == 0 and fire
                         and t-1 in rows and rows[t-1][2:] == [0,0]), None)
            if edge is None:
                continue
            opts = options(mask, p, s, edge)
            j = good(opts)
            counts['resets'] += 1
            after = next((r for r in j['lane'] if r[0] == edge+1), None)
            if not after or min(after[1:3]) < 0 or after[3] != 1:
                continue
            bad = fault(binary, opts, j)
            if observe is not None:
                observe(bad, opts)
            counts['detected'] += 1
            counts['same'] += (j['c'],j['cycles']) == (bad['c'],bad['cycles'])
            earliest.append(edge)
            key = (edge, mask, p, s)
            first = key if first is None else min(key, first)
        yield dict(period=period, baselines=counts['base'], resets=counts['resets'],
                   detected=counts['detected'], same_dot_and_time=counts['same'],
                   earliest_reset=min(earliest, default=''))
        counts.clear()
    if first != (16, '010', 1, 1):
        raise ValueError(f'unexpected earliest witness {first}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--sweep', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        binary = build(folder)
        artifacts = {DATA: demo(binary)}
        if args.sweep:
            rows = list(sweep(binary))
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
            artifacts[CSV] = buf.getvalue()
            print(buf.getvalue(), end='')
        for path, content in artifacts.items():
            if args.write:
                path.write_text(content, encoding='utf-8')
            elif path.read_text(encoding='utf-8') != content:
                raise ValueError('changed fixture '+path.name)
    print('Reset 16, first wrong owner 17, first wrong handshake 19')
