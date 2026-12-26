"""Predict the first skipped clear from clean histories with at most one reset."""
from dataclasses import replace
from itertools import combinations, islice
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.reset_origin import BASE, DATA, instrument, reference, require, run, workload


def positions(beats, n):
    """Accepted bytes in the current word just before each potential reset."""
    count = 0
    result = []
    for index, _, last, fire in islice(beats, n):
        result.append(count)
        if fire:
            require(index == count and last == int(index == 3), 'unexpected byte order')
            count = (count + 1) % 4
    require(len(result) == n, 'short clean history')
    return result


def predict_pairs(clean, n):
    """Yield (first reset, second reset, first skipped clear, stale byte count).

    The no-reset prefix fixes state before the first reset. Only if the
    counter is zero there can we safely follow a clean single-reset history.
    """
    if type(n) != int or n < 2:
        raise ValueError('need two or more clocks')
    initial = positions(clean(()), n)
    for a in range(n-1):
        if initial[a]:
            for b in range(a+1, n):
                yield a, b, a, initial[a]
        else:
            after = positions(clean((a,)), n)
            for b in range(a+1, n):
                yield a, b, b if after[b] else -1, after[b]


def check(source, cfg, binary=None):
    calls = 0

    def clean(edges):
        nonlocal calls
        calls += 1
        return reference(*source[:2], replace(cfg, resets=edges))

    # Compute predictions before consulting either set of labels.
    predictions = list(predict_pairs(clean, 92))
    require([(a,b) for a,b,_,_ in predictions] == list(combinations(range(92),2)), 'pair order')
    if binary is None:
        record = json.loads(DATA.read_text().removeprefix('const resetOrigin = ').removesuffix(';\n'))
        singles = [r[1] for r in record['single']]
        labels = [(r[1],r[3]) for r in record['pairs']]
    else:
        def witness(edges):
            c = replace(cfg, resets=edges)
            job = run(*source[0], **source[1], observe='data', binary=binary,
                      capture=c.prefix(), service=c.service, peer=c.peer, sink_bits=8)
            require(job['c'] == source[2]['c'], 'unexpected matrix result')
            return job['origin'], job['skipped_bytes']
        singles = [witness((t,))[0] for t in range(92)]
        labels = (witness((a,b)) for a,b,_,_ in predictions)

    hits = missed = masked = 0
    for (a,b,origin,offset), actual in zip(predictions, labels, strict=True):
        require((origin,offset) == actual, f'prefix mismatch at resets {a}, {b}')
        either = singles[a] >= 0 or singles[b] >= 0
        hits += origin >= 0
        missed += origin >= 0 and not either
        masked += origin < 0 and either
    print(cfg.service, 'histories, skipped clears, misses and false alarms from singles',
          calls, hits, missed, masked)
    return calls, hits, missed, masked


if __name__ == '__main__':
    source = workload()
    require(check(source, BASE) == (60,2416,246,246), 'base sweep changed')
    slower = replace(BASE, service=('1','10000000'))
    with TemporaryDirectory() as folder:
        require(check(source, slower, instrument(folder)) == (60,2111,67,372),
                'slow sweep changed')
