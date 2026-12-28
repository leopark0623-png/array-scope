"""Compare two live store monitors against a full Python port reference."""
from collections import Counter
from itertools import combinations
from math import comb
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.port_capture import CASES, run
from verify.port_capture import audit, require


def counts(n):
    # Every set of four distinct positions with XOR zero gives three pairs
    # of pairs with equal XOR. Equal-XOR distinct pairs cannot share an index.
    buckets = Counter(i ^ j for i, j in combinations(range(n), 2))
    collisions = sum(comb(count, 2) for count in buckets.values()) // 3
    return [(comb(n, k), collisions if k == 4 else 0) for k in range(1, 5)]


def main():
    windows = []
    expected = []
    for case, clock in [(0, 18), (1, 18), (1, 39)]:
        job = CASES[case]
        reference = run(job)
        audit(job, reference)
        trace = reference['trace']
        interval = trace[clock:clock+3]
        require([p['ready'] for p in interval] == [False, False, True], 'wrong handshakes')
        first = interval[0]
        require(first['panel'] == 'C' and all(
            (p['panel'], p['target'], p['offset'], p['data']) ==
            ('C', first['target'], first['offset'], first['data']) for p in interval),
            'need a stable store')
        data = bytes.fromhex(first['data'])
        windows.append([clock, first['target'], first['offset'], len(data), *data])
        expected.extend(counts(8*len(data)))
        if clock == 18:
            for mode in (1, 2):
                live = run(job, watch=mode, trace=False)
                require(not live['trace'] and live['c'] == reference['c'] and
                        live['stats'] == reference['stats'], 'observer changed run')
                print('case', case, live['store_watch'])
    stdin = ''.join(' '.join(map(str, row))+'\n' for row in windows)
    stdout = subprocess.check_output([ROOT/'build'/'store-watch'], input=stdin, text=True, timeout=60)
    actual = [tuple(map(int, line.split())) for line in stdout.splitlines()]
    require(actual == expected, 'C++ counts disagree with pair partition')
    for i, row in enumerate(windows):
        print(row[3], 'bytes, (trials, indexed misses) by weight', actual[i*4:i*4+4])
    print('Total exact detections', sum(x for x, _ in actual),
          'indexed misses', sum(y for _, y in actual))


if __name__ == '__main__':
    main()
