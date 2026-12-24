"""Partition sparse credit schedules by their first observable difference."""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from itertools import product
import json
from math import comb
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.capacity import HERE, WATCH, HEADER, batch_run, records, require
from examples.reduce_bursts import conflict, trace, wide


@dataclass
class Run:
    rows: list
    debt: list
    result: int
    values: tuple


def captures(jobs):
    """Read the pending count *before* service and independently audit each run."""
    for start in range(0, len(jobs), 24):
        batch = jobs[start:start+24]
        out, raw = batch_run(WATCH, batch, '--sideband', '--slow-read', '0')
        lead, *samples = raw.split(HEADER + '\n')
        require(not lead, 'unexpected pin preamble')
        for job, events, pins in zip(batch, records(out), samples, strict=True):
            r = trace(job, events, pins, 0)
            before = [0] + [int(x.split()[3]) for x in events if x.startswith('balance ')]
            require(len(before) == r.idle + 1 and before[-1] == 0, 'incomplete balance')
            before.pop()
            issued = dict(r.issues)
            rows = [(issued.get(t), line) for t, line in enumerate(pins.splitlines())]
            require(len(rows) == r.idle and len(issued) == len(r.issues), 'bad issue or pin count')
            yield Run(rows, before, r.result, r.values)


def difference(ref, run):
    require(ref.values == run.values, 'different product')
    for t, (a, b) in enumerate(zip(ref.rows, run.rows)):
        if a != b:
            return t
    # Terminal checks never justify pruning an earlier service opportunity.
    if len(ref.rows) != len(run.rows) or ref.result != run.result:
        return min(len(ref.rows), len(run.rows))
    return -1


def partition(base, ref, grants, budget):
    """A node fixes only choices that actually change service, in time order."""
    mask = base.sink[2]
    require(base.sink[:2] == (2, 1) and not base.bursts and base.feedback == 1,
            'expected registered two-entry sink at width one')
    require(tuple(sorted(set(grants))) == grants and len(grants) <= 256 and
            all(type(t) is int and 0 <= t < len(ref.rows) and mask[t % len(mask)] == '1'
                for t in grants), 'invalid grant domain')
    require(type(budget) is int and 0 <= budget <= min(len(grants), 4), 'invalid budget')
    counts = [Counter() for _ in range(budget + 1)]
    winners, closest, levels = [], {}, []
    # (double transfers, forced single transfers, parent evidence)
    frontier = [((), 0, None)]
    edges = 0
    cuts = {}
    samples = {}
    for size in range(budget + 1):
        levels.append(len(frontier))
        jobs = [wide(base, g) if g else base for g, _, _ in frontier]
        children = []
        for (chosen, fixed, parent), run in zip(frontier, captures(jobs), strict=True):
            edges += len(run.rows)
            if parent is not None:
                t = chosen[-1]
                require(parent.rows[:t] == run.rows[:t] and
                        parent.debt[:t+1] == run.debt[:t+1] and run.debt[t] == 2,
                        'future grant changed a prefix')
            cut = difference(ref, run)
            cuts[','.join(map(str, chosen))] = cut
            if cut >= 0:
                pair = (ref.rows[cut] if cut < len(ref.rows) else None,
                        run.rows[cut] if cut < len(run.rows) else None)
                require(samples.setdefault(cut, pair) == pair, 'ambiguous example for edge')
            if cut == -1:
                winners.append(chosen)
            elif size not in closest or cut > closest[size]['edge']:
                closest[size] = dict(edge=cut, peaks=chosen,
                                     target=ref.rows[cut] if cut < len(ref.rows) else None,
                                     observed=run.rows[cut] if cut < len(run.rows) else None)
            # Include the mismatch edge. A grant on it can still change the issue.
            last = chosen[-1] if chosen else -1
            for t in grants:
                if t <= last or t >= len(run.rows) or (cut >= 0 and t > cut):
                    continue
                if run.debt[t] == 2:
                    if size < budget:
                        children.append((chosen + (t,), fixed, run))
                    fixed += 1
            # Schedules not sent to a child can spend any remaining permits
            # on inert edges or after the first irreversible mismatch.
            free = len(grants) - fixed - size
            require(free >= 0, 'overlapping decisions')
            for k in range(size, budget + 1):
                ways = comb(free, k - size)
                if ways:
                    counts[k][cut] += ways
        frontier = children
    for k, h in enumerate(counts):
        require(sum(h.values()) == comb(len(grants), k), 'incomplete partition')
    return counts, winners, levels, closest, edges, cuts, samples


def study(delay):
    base = replace(conflict(), delay=delay)
    ref, = captures([wide(base)])
    mask = base.sink[2]
    grants = tuple(t for t in range(len(ref.rows)) if mask[t % len(mask)] == '1')
    hist, winners, levels, closest, edges, cuts, samples = partition(base, ref, grants, 4)
    require(winners and all(len(g) == 4 for g in winners), 'minimum changed')
    choices = [sorted(set(group)) for group in zip(*winners, strict=True)]
    require(list(product(*choices)) == winners, 'non-Cartesian match set')
    return dict(delay=delay, baseline=base.line().strip(), reference=wide(base).line().strip(), idle=len(ref.rows), result=ref.result,
                grants=grants, replays=levels, checked_edges=edges, closest=closest,
                histogram=[dict(sorted(h.items())) for h in hist], choices=choices,
                matches=winners, total=sum(sum(h.values()) for h in hist)), dict(cuts=cuts, samples=samples)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data, lookup = [], []
    for delay in (21, 42):
        row, tree = study(delay)
        data.append(row)
        lookup.append(dict(tree, **{k: row[k] for k in
                       ('delay', 'baseline', 'reference', 'idle', 'choices', 'grants', 'histogram')}))
        print(delay, row['total'], row['replays'], len(row['matches']), row['choices'])
    for name, contents in [
        ('grant_search.json', json.dumps(data, indent=2) + '\n'),
        ('grant_tree.js', 'const studies = ' + json.dumps(lookup,separators=(',', ':')) + ';\n')
    ]:
        path = HERE / name
        if args.check:
            require(path.read_text() == contents, 'stale ' + name)
        else:
            path.write_text(contents)
