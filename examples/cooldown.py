"""Evaluate a short last-ID reservation window on matched reset schedules."""
import argparse
from itertools import product
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.retry_guard import POLICIES, Capture, chain, measure, record, require

RULES = POLICIES + ('cooldown',)
DATA = ROOT / 'examples' / 'cooldown-data.js'


def families():
    """Each latency and sink combination gets the same three continuations."""
    rng = random.Random(151)
    for first, retry, ready in product((19, 37, 57, 83), (14, 42, 71, 97, 139, 179),
                                        ('1', '10010', '00101', '00001', '00000001', '1101101')):
        t = rng.randint(47, 65)
        yield first, retry, ready, ((t,), (t, t+rng.randint(3, 8)), (t, t+rng.randint(9, 63)))


def evaluate(family, ids):
    first, retry, ready, schedules = family
    source = chain()
    rows = [dict(resets=list(edges), results=[]) for edges in schedules]
    for rule in RULES:
        baseline = None
        for row, edges in zip(rows, schedules, strict=True):
            cfg = Capture(2, 0, first, retry, ready, edges, ids, rule)
            job, summary = measure(source, cfg)
            run = record(job, summary, cfg)
            if baseline is None:
                baseline = job['coupled']
            else:
                # The second reset itself may change that edge's response.
                stop = edges[-1]
                require(job['coupled'][:stop] == baseline[:stop], 'future reset changed prefix')
            row['results'].append([run[k] for k in ('joint', 'publish', 'waits', 'wasted')])
    return rows


def stress():
    """A second distribution without conditioning on a short reset gap."""
    rng = random.Random(15101)
    for _ in range(256):
        first, retry = rng.randint(1, 128), rng.randint(1, 256)
        period = rng.randint(1, 16)
        phase = rng.randrange(period)
        ready = '0'*phase + '1' + '0'*(period-phase-1)
        edges = tuple(sorted(rng.sample(range(12, 181), rng.randint(2, 7))))
        yield first, retry, ready, (edges,)


def stats(rows, index):
    selected = [r['results'][index] for r in rows]
    times = [s[0] for s in selected]
    gaps = [t - min(x[0] for x in r['results']) for r, t in zip(rows, times, strict=True)]
    delta = [t - r['results'][0][0] for r, t in zip(rows, times, strict=True)]
    return dict(count=len(rows), total=sum(times), matrix=sum(x[1] for x in selected),
                waits=sum(x[2] for x in selected), wasted=sum(x[3] for x in selected),
                regret=sum(gaps), worst=max(gaps), peak=max(times),
                faster=sum(d < 0 for d in delta), slower=sum(d > 0 for d in delta))


def summarize(rows):
    def delta(row):
        return row['results'][3][0] - row['results'][0][0]

    def regret(row):
        joint = [r[0] for r in row['results']]
        return joint[3] - min(joint)

    return dict(stats=[stats(rows, i) for i in range(len(RULES))],
                examples=[min(rows, key=delta), max(rows, key=delta), max(rows, key=regret)])


def sweep():
    data = {}
    for ids in (2, 3, 4):
        groups = [[], [], []]
        for first, retry, mask, schedules in families():
            rows = evaluate((first, retry, mask, schedules), ids)
            for group, row in zip(groups, rows, strict=True):
                row['input'] = [first, retry, mask]
                group.append(row)
        other = []
        for family in stress():
            row, = evaluate(family, ids)
            row['input'] = list(family[:3])
            other.append(row)
        summaries = [summarize(rows) for rows in [sum(groups, []), *groups, other]]
        print(ids, 'paired', summaries[0]['stats'], flush=True)
        print(ids, 'stress', summaries[-1]['stats'], flush=True)
        data[str(ids)] = summaries
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    data = sweep()
    text = 'const cooldownStudy = ' + json.dumps(data, separators=(',', ':')) + ';\n'
    if args.write:
        DATA.write_text(text)
    require(DATA.read_text() == text, 'stale cooldown study')
