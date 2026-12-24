"""Reduce a credit-return reversal under three observable contracts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from itertools import combinations, product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.capacity import HERE, WATCH, HEADER, audit, batch_run, ledger, parse, records, require
from verify.return_credits import check_returns


def conflict():
    return parse('2 42 1001 0 1 pool double 20 1 11 1 lend_buf_fb1 3 2 extra 9 '
                 'mesh shift 0 oldest 3 2 shape 3 9 3 0 sink 2 1 10010')


def wide(c, bursts=()):
    return replace(c, sink=(2, 2, c.sink[2]), bursts=bursts)


@dataclass
class Trace:
    result: int
    idle: int
    values: tuple
    issues: list
    reuse: set
    doubles: list
    pins: str


def trace(job, events, pins, slow):
    require(parse(job.line()) == job, 'stimulus round trip')
    report = audit(job, [HEADER, *pins.splitlines()], events, slow_read=slow)
    require(not report['first'] and not report['changes'], 'operand mismatch')
    check_returns(job, events)
    counts, _, _ = ledger(job, events)
    t = 0
    issues, reuse, doubles = [], set(), []
    for line in events:
        if line.startswith('issue '):
            issues.append((t, line[6:]))
        elif line == 'wait reuse':
            reuse.add(t)
        elif line.startswith('balance ') and line.endswith(' 2'):
            doubles.append(t)
        elif line.startswith(('tick ', 'reset ', 'tail ')):
            t += 1
    require(report['publication'] + counts['tail'] == t == report['edges'], 'bad drain')
    return Trace(report['publication'], t, tuple(report['product']), issues, reuse, doubles, pins)


def replay(jobs, slow):
    flags = [] if slow is None else ['--slow-read', str(slow)]
    for i in range(0, len(jobs), 24):
        group = jobs[i:i+24]
        out, raw = batch_run(WATCH, group, '--sideband', *flags)
        lead, *samples = raw.split(HEADER + '\n')
        require(not lead, 'bad pin header')
        for job, events, pins in zip(group, records(out), samples, strict=True):
            yield trace(job, events, pins, slow)


def signature(a, b):
    """Identify the first displaced read and the late reuse stall."""
    require(a.values == b.values and len(a.issues) == len(b.issues), 'different work')
    if b.result <= a.result or len(a.issues) < 2 or a.issues[-2][0] not in b.reuse:
        return None
    for index, (left, right) in enumerate(zip(a.issues, b.issues)):
        if left != right:
            return index, left[0] - right[0], left[1], right[1]
    return None


def shapes(shape):
    seed = conflict()
    jobs = [job for delay in range(2, seed.delay + 1)
            for base in [replace(seed, shape=shape, delay=delay)]
            for job in (base, wide(base))]
    hits = []
    edges = 0
    for slow in (0, None):
        runs = iter(replay(jobs, slow))
        for i in range(0, len(jobs), 2):
            a, b = next(runs), next(runs)
            edges += a.idle + b.idle
            key = signature(a, b)
            if key and slow == 0:
                hits.append(dict(shape=shape, delay=jobs[i].delay, signature=key,
                                 result=[a.result, b.result]))
        require(next(runs, None) is None, 'extra replay')
    return hits, edges


def classify(a, b, candidate):
    """Compare the candidate to the full-width run using increasing fidelity."""
    wanted = signature(a, b)
    require(wanted is not None, 'missing reference reversal')
    if signature(a, candidate) != wanted or (candidate.result, candidate.idle) != (b.result, b.idle):
        return 0
    if candidate.issues != b.issues:
        return 1
    return 2 if candidate.pins != b.pins else 3


def reduce_case(base):
    a, b = replay([base, wide(base)], 0)
    require(len(b.doubles) <= 16, 'subset search budget')
    mask = base.sink[2]
    grants = [t for t in range(max(a.idle, b.idle)) if mask[t % len(mask)] == '1']
    matches, late = [], []
    winners = {}
    stages = []
    edges = 0
    for size in range(1, len(b.doubles) + 1):
        # All singletons, then subsets of double transfers in the original trace.
        schedules = list(combinations(grants if size == 1 else b.doubles, size))
        jobs = [wide(base, g) for g in schedules]
        counts = [0, 0, 0]
        for g, candidate, window in zip(schedules, replay(jobs, 0), replay(jobs, None), strict=True):
            require(window.values == a.values, 'changed timed product')
            edges += candidate.idle + window.idle
            level = classify(a, b, candidate)
            if size == 1 and candidate.result > a.result:
                late.append(g[0])
                if level:
                    matches.append(g[0])
            for i in range(level):
                counts[i] += 1
                winners.setdefault(('split', 'issues', 'pins')[i], dict(
                    bursts=g, actual=candidate.doubles, result=candidate.result, idle=candidate.idle,
                    timed=[window.result, window.idle],
                    different_issues=sum(x != y for x, y in zip(b.issues, candidate.issues)),
                    different_samples=sum(x != y for x, y in zip(
                        b.pins.splitlines(), candidate.pins.splitlines(), strict=True))))
        stages.append(dict(size=size, tested=len(jobs), matches=counts))
        if 'pins' in winners:
            break
    require('pins' in winners, 'no exact replay')
    return dict(line=base.line().strip(), grants=len(grants), late=late, matched=matches,
                original=b.doubles, stages=stages, winners=winners, candidate_edges=edges)


def study():
    seed = conflict()
    a, b = replay([seed, wide(seed)], 0)
    key = signature(a, b)
    require(key is not None, 'seed lost')
    m, k, n = seed.shape
    domain = list(product(range(1, m+1), range(2, k+1), range(1, n+1)))
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(shapes, domain))
    hits = [r for rows, _ in results for r in rows if r['signature'] == key]
    best = min(hits, key=lambda r: (r['shape'][0]*r['shape'][1]*r['shape'][2],
                                    r['delay'], r['shape']))
    short = replace(seed, shape=best['shape'], delay=best['delay'])
    return dict(shape_delay_pairs=len(domain)*(seed.delay-1), shape_edges=sum(e for _,e in results),
                hits=hits, seed=reduce_case(seed), reduced=reduce_case(short))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = study()
    path = HERE / 'burst_search.json'
    content = json.dumps(data, indent=2, sort_keys=True) + '\n'
    if args.check:
        require(path.read_text() == content, 'stale burst search')
    else:
        path.write_text(content)
    print(data['shape_delay_pairs'], 'shape-delay pairs, reduced cases', data['reduced']['winners'])
