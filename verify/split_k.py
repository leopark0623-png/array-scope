"""Audit split-K with direct prefix dots and periodic grant calendars."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'build/split-k'


def run(a, b, depth, budget, masks=('1', '1', '1'), reset=-1, trace=True, binary=BINARY):
    shape = (len(a), len(b), len(b[0]))
    tokens = [*shape, depth, budget, *masks, reset, int(trace)]
    tokens.extend(x for row in a + b for x in row)
    raw = subprocess.check_output([binary], input=' '.join(map(str, tokens)), text=True, timeout=30)
    return json.loads(raw)


def expected(a, b, depth, budget, masks=('1', '1', '1'), reset=-1, trace=True):
    m, k, n = len(a), len(b), len(b[0])
    pairs = list(range(0, m*n, 2))
    space = depth*(m+n)
    kept = 0
    if k > depth:
        for j in pairs:
            width = min(m*n-j, 2)
            if space + width*4 > budget:
                break
            space += width*4
            kept += width

    # No PE state, spilled data or sign decoding in the reference.
    columns = list(zip(*b))

    def dot(end):
        return [sum(x*y for x, y in zip(row[:end], col)) for row in a for col in columns]

    def commands():
        previous = []
        for start in range(0, k, depth):
            end = min(start+depth, k)
            size = end-start
            for op, length in [('A', size*m), ('B', size*n)]:
                for index in range(0, length, 8):
                    yield op, start, index, min(length-index, 8), 0, 0
            for step in range(size + m + n - 2):
                yield 'T', start, step, 0, 0, 0
            merged = dot(end)+[0] if trace else [0]*(m*n+1)
            for j in pairs:
                width = min(m*n-j, 2)
                if start and j >= kept:
                    yield 'R', start, j, 4*width, *previous[j:j+2]
                yield 'M', start, j, width, *merged[j:j+2]
                if end == k or j >= kept:
                    yield 'C' if end == k else 'W', start, j, 4*width, *merged[j:j+2]
            previous = merged

    read, write, enable = masks
    ready = dict(A=read, B=read, R=read, W=write, C=write, T=enable, M='1')
    delays = {op: [(s+s).index('1', i)-i for i in range(len(s))] for op, s in ready.items()}
    events = []
    now = waits = resets = 0
    traffic = dict.fromkeys('ABRWC', 0)
    while True:
        for op, base, pos, amount, x, y in commands():
            table = delays[op]
            grant = now + table[now % len(table)]
            restart = now <= reset <= grant
            stop = reset if restart else grant
            waits += stop-now
            if trace:
                events.extend([op, base, pos, amount, 0, x, y] for _ in range(stop-now))
                events.append(['X', 0, 0, 0, 1, 0, 0] if restart else [op, base, pos, amount, 1, x, y])
            now = stop+1
            if restart:
                resets += 1
                break
            if op in traffic:
                traffic[op] += amount
        else:
            break
    return dict(c=dot(k), cycles=now, waits=waits, resets=resets, events=events,
                bytes=traffic, scratch=space, kept=kept)


def compare(actual, reference):
    for tick, (left, right) in enumerate(zip(actual['events'], reference['events'])):
        if left != right:
            raise ValueError(f'clock {tick} got {left}, expected {right}')
    if len(actual['events']) != len(reference['events']):
        raise ValueError('trace length mismatch')
    for key, value in reference.items():
        if actual[key] != value:
            raise ValueError(f'{key} differs')
