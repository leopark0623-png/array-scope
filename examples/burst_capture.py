"""Reproduce two identical logs with different recorder histories."""
import argparse
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from examples.sample_gap import capture, csv, project
from verify.burst_capture import analyze, boundaries


def record(x, start, repeat):
    return [row for i,row in enumerate(x) if not start <= i < start+3
            for _ in range(1 + (i == repeat))]


def offset(edge, start, repeat):
    return int(repeat < edge) - min(3, max(0, edge-start))


def sweep(x):
    # Group by complete observed tuples. Distinct source indices need not
    # produce distinct tuples, even with a free-running Gray marker.
    groups = defaultdict(list)
    for start in range(len(x)-2):
        for r in range(len(x)):
            if not start <= r < start+3:
                groups[tuple(record(x,start,r))].append((start,r))
    return groups


def ambiguous(groups, cuts, code=None):
    count = 0
    for edits in groups.values():
        if len(edits) < 2:
            continue
        signatures = defaultdict(int)
        for d,r in edits:
            raw = tuple(offset(c,d,r) for c in cuts)
            key = raw if code is None else tuple(code[v+3] for v in raw)
            signatures[key] += 1
        count += sum(n for n in signatures.values() if n > 1)
    return count


def partitions(prefix=(0,)):
    # Assign labels in order of first use. This removes color permutations.
    if len(prefix) == 5:
        yield prefix
    else:
        for label in range(max(prefix)+2):
            yield from partitions(prefix+(label,))


def run(x):
    groups = sweep(x)
    cuts = boundaries(x)
    print('Injected histories', sum(map(len,groups.values())))
    print('Distinct logs', len(groups))
    for name, plan in [('none',[]), ('every 16',range(16,len(x),16)),
                       ('every 8',range(8,len(x),8)), ('every 4',range(4,len(x),4)),
                       ('greedy',cuts)]:
        print(name, len(plan), 'counts,', ambiguous(groups,plan), 'ambiguous histories')
    pairs = {y:v for y,v in groups.items() if len(v)>1}
    best = {}
    for code in partitions():
        size = max(code)+1
        best[size] = min(best.get(size, len(x)**2), ambiguous(pairs, cuts, code))
    print('Best ambiguity by alphabet size', best)
    print('Cuts before', cuts)
    if best != {1:1014, 2:186, 3:78, 4:32, 5:0}:
        raise AssertionError('unexpected offset compression results')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--example', type=Path, help='new folder for a collision and both counts')
    args = cli.parse_args()
    ref, samples = capture()
    x = project(samples,2)
    if not args.example:
        run(x)
        return
    y = record(x,3,2)
    if y != record(x,3,6) or analyze(x,y)['histories'] != 2:
        raise AssertionError('expected a collision')
    try:
        args.example.mkdir()
        (args.example/'reference.csv').write_text(ref, encoding='ascii')
        (args.example/'samples.csv').write_text(csv(2,y), encoding='ascii')
        for r in (2,6):
            rows = ''.join(f'{c},{offset(c,3,r)}\n' for c in boundaries(x))
            (args.example/f'repeat{r}.csv').write_text('before,offset\n'+rows, encoding='ascii')
    except OSError as error:
        cli.error(str(error))


if __name__ == '__main__':
    main()
