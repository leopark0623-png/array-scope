"""Compare read cancellation, publication and full trace drain with equal payload storage."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.payload import experiment
from verify.buffered_read import audit
from verify.coupled import BINARY, Capture
from verify.diagnose import require
from verify.posted import JobDelays
from verify.spill_arrivals import simulate

PROBE = ROOT/'build/buffered-read'
DATA = ROOT/'examples/buffered_read-data.js'


def inputs(reset):
    args, opts = experiment([(2, 4, 4, 2)]*3, (35, reset), tags=(2, 4, 1))
    x, b = opts['replace'][2][0]
    opts['replace'][2][0] = ([[-v for v in row] for row in x], b)
    opts['posted'] = ('guarded', 4, JobDelays(((1, 64), (1, 1), (1, 1))), '10000000001')
    return (*args[:3], 44), opts


def replay(reset, delay, policy):
    args, opts = inputs(reset)
    case = (args, opts, Capture(1, 0, delay), 2)
    job = simulate(*case, PROBE, policy)
    plain = simulate(*case, BINARY, policy)
    require(plain == {k: v for k, v in job.items() if k != 'buffered_reads'},
            'instrumentation changed execution')
    a, b = opts['replace'][2][-1]
    gold = [sum(x*y for x, y in zip(row, col, strict=True))
            for row in a for col in zip(*b, strict=True)]
    require(job['c'] == gold, 'wrong third product')
    return job, audit(job)


def pair(delay, reset=88):
    """Report physical times. Sequence 8 must be the same read in both runs."""
    rows = []
    for policy in ('split', 'bounded'):
        job, reads = replay(reset, delay, policy)
        enabled = [t for t, r in enumerate(job['coupled']) if r[19]]
        issue, arrival, cancel, retire = reads[8]
        require(issue == enabled[84] and arrival == issue+1, 'different read')
        require(job['events'][84][:4] == ['R', 2, 2, 8], 'different address')
        require(job['events'][reset][0] == 'X', 'missing reset')
        if reset == 88:
            second = max(56, 12+delay+1)
            third = second + max(55, delay+1)
            appends = [t for t, r in enumerate(job['coupled']) if r[12] >= 0]
            require(appends == [12, second, third], 'unexpected trace append')
            tail = 57 if policy == 'split' else 44
            require(job['publication_clocks'] == third+tail, 'publication mismatch')
            require(len(job['coupled']) == third+max(tail, delay+2), 'drain mismatch')
        rows.append(dict(arrival=arrival, reset=enabled[reset], retire=retire,
                         cancelled=cancel is not None,
                         register=job['buffered_reads'][retire][3:],
                         publish=job['publication_clocks'], finish=len(job['coupled'])))
    require(rows[0]['arrival'] == rows[1]['arrival'] and rows[0]['reset'] == rows[1]['reset'],
            'unaligned clocks')
    return rows


def sweep():
    grid = []
    for d in range(1, 129):
        a, b = pair(d)
        require(a['cancelled'] and not b['cancelled'], 'wrong ownership')
        require(a['register'] == [-1, 0, 0] and b['register'] == [8, -53, -5],
                'wrong register payload')
        grid.append([a, b])
    return grid


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--delay', type=int, choices=range(1, 129), metavar='1..128')
    args = parser.parse_args()
    if args.delay is not None:
        if args.write:
            parser.error('regenerate only with the full sweep')
        print(json.dumps(pair(args.delay), indent=2))
    else:
        data = 'const bufferedReads = '+json.dumps(sweep(), separators=(',', ':'))+';\n'
        if args.write:
            DATA.write_text(data)
        require(DATA.read_text() == data, 'stale buffered read replay')
        print('128 pairs verified against uninstrumented runs and independent checks')
