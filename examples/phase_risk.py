"""Exact worst completion time over unknown launch phases of a four-tile job."""
import argparse
from dataclasses import dataclass
from math import gcd

from fair_bus import capture, chain
from wait_bounds import monitor, table, validate, workload


def rotate(mask, n):
    i = n % len(mask)
    return mask[i:] + mask[:i]


def primitive(mask):
    validate(mask)
    return mask[:(mask + mask).index(mask, 1)]


def job(read, write, guarded):
    if guarded:
        return dict(chain(), bus='fair', pack_ahead='guarded', read=read,
                    write=write, reset=9999)
    return workload(read, write)


def simulate(read, write, guarded):
    cfg = job(read, write, guarded)
    run = capture(**cfg)
    trace = run['trace']
    first = trace[0]
    if first['panel'] != 'A' or not first['valid'] or not first['ready']:
        raise ValueError('expected an immediate first read')
    if any(e['phase'] == 'reset' for e in trace) or trace[-1]['phase'] != 'commit':
        raise ValueError('need an uninterrupted job through commit')
    monitor(cfg, run)
    if run['c'] != [[2*i for i in range(1, 8)], [4*i for i in range(1, 8)]]:
        raise ValueError('wrong matrix result')
    return len(trace)


@dataclass
class Search:
    worst: int
    shifts: list
    calls: int
    period: int
    bounds: list
    # Only complete mode materializes the launch grid, indexed by shift and phase.
    grid: list


def solve(read, write, *, guarded=False, cap=None, complete=False, evaluate=simulate):
    """Return every minimax shift, optionally under a steady request latency cap."""
    if cap is not None and (type(cap) is not int or cap < 1):
        raise ValueError('cap must be a positive integer')
    a, b = primitive(read), primitive(write)
    m, n = len(a), len(b)
    classes = gcd(m, n)
    period = m*n // classes
    bounds = [max(map(max, table(a, rotate(b, s)))) for s in range(classes)]
    eligible = [s for s in range(classes) if cap is None or bounds[s] <= cap]
    if not eligible:
        raise ValueError('no shift meets the request cap')

    # Each possible first grant has a preceding gap. Launch just after
    # the previous one to realize the greatest delay for that same suffix.
    grants = []
    for i, bit in enumerate(a):
        if bit == '1':
            gap = 1
            while a[(i-gap) % m] != '1':
                gap += 1
            grants.append((gap-1, i))
    grants.sort(reverse=True)
    suffix = {}
    scores = {}
    incumbent = None
    for s in range(classes):
        if not complete and s not in eligible:
            continue
        peak = 0
        # Reachable phase pairs satisfy j - i = s (mod gcd).
        pairs = ((delay, i, j) for delay, i in grants
                 for j in range((i+s) % classes, n, classes))
        for delay, i, j in pairs:
            clocks = evaluate(rotate(a, i), rotate(b, j), guarded)
            if type(clocks) is not int or clocks <= 0 or delay + clocks >= 9999:
                raise ValueError('invalid duration or reset horizon reached')
            suffix[i, j] = clocks
            peak = max(peak, delay + clocks)
            # Equality may still yield another optimum.
            if not complete and incumbent is not None and peak > incumbent:
                break
        else:
            if s in eligible:
                scores[s] = peak
                incumbent = min(scores.values())

    shifts = [s for s in range(len(write)) if scores.get(s % classes) == incumbent]
    grid = []
    if complete:
        waits = [rotate(a, t).index('1') for t in range(m)]
        for s in range(len(write)):
            row = []
            for t in range(period):
                delay = waits[t % m]
                grant = t + delay
                row.append(delay + suffix[grant % m, (grant+s) % n])
            grid.append(row)
    return Search(incumbent, shifts, len(suffix), period,
                  [bounds[s % classes] for s in range(len(write))], grid)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('read', nargs='?', default='110010000101')
    parser.add_argument('write', nargs='?', default='001001101100')
    parser.add_argument('--guarded', action='store_true')
    parser.add_argument('--cap', type=int, help='maximum steady request latency in clocks')
    parser.add_argument('--complete', action='store_true', help='include every shift and launch')
    args = parser.parse_args()
    try:
        result = solve(**vars(args))
    except ValueError as error:
        parser.error(str(error))
    print('optimal left shifts', *result.shifts)
    print('worst job clocks', result.worst, 'C++ runs', result.calls,
          'grid cells', result.period * len(args.write))
    if result.grid:
        print('shift request-bound worst launch-times')
        for shift, row in enumerate(result.grid):
            print(shift, result.bounds[shift], max(row), *row)
