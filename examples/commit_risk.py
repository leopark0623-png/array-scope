"""Bound time to visible results without expanding all three ready calendars."""
import argparse
from bisect import bisect_right
from dataclasses import dataclass
from math import gcd

from phase_risk import job, primitive, rotate, solve


@dataclass(frozen=True)
class Shift:
    worst: int
    launch: int
    offered: int  # zero-based local clock
    stalls: int
    misses: int
    first_period: int
    loose: int


@dataclass(frozen=True)
class Report:
    period: int
    shifts: list
    best: list
    fewest_misses: list
    sink_steps: int


def project(base, commit, deadline, cap=None, *, commit_mode='immediate'):
    """Use a complete, always-ready commit grid from phase_risk.solve."""
    if type(deadline) is not int or deadline <= 0:
        raise ValueError('deadline must be a positive number of clocks')
    if cap is not None and (type(cap) is not int or cap <= 0):
        raise ValueError('invalid request cap')
    if base.period <= 0 or not base.grid or len(base.grid) != len(base.bounds) or any(
            len(row) != base.period for row in base.grid):
        raise ValueError('need the complete read/write grid')
    eligible = [s for s, b in enumerate(base.bounds) if cap is None or b <= cap]
    if not eligible:
        raise ValueError('no shift meets the request cap')

    mask = primitive(commit)
    p, q = base.period, len(mask)
    g = gcd(p, q)
    repeats = q // g
    if commit_mode not in ('immediate','observed'):
        raise ValueError('expected immediate or observed')
    # Observation consumes the first offer clock even if a slot is open.
    # Start the slot search one clock later, keeping absolute mask phase.
    skip = int(commit_mode == 'observed')
    lag = [skip + rotate(mask, i+skip).index('1') for i in range(q)]
    # Each projected offer phase visits exactly its residue class modulo g.
    # Share sorted delays for threshold counts. Keep the first maximizing
    # repeat separately because its index depends on the starting phase.
    delays = [sorted(lag[r::g]) for r in range(g)]
    witness = [next(k for k in range(repeats)
                    if lag[(i+k*p) % q] == delays[i % g][-1]) for i in range(q)]
    worst_lag = max(lag)
    rows = []
    for row in base.grid:
        worst = misses = first = 0
        start = offer = stalls = 0
        for t, duration in enumerate(row):
            if type(duration) is not int or duration <= 0:
                raise ValueError('invalid base duration')
            phase = (t + duration - 1) % q
            options = delays[phase % g]
            first = max(first, duration + lag[phase])
            misses += repeats - bisect_right(options, deadline - duration)
            cost = duration + options[-1]
            launch = t + p*witness[phase]
            if cost > worst or (cost == worst and launch < start):
                worst, start, offer, stalls = cost, launch, duration-1, options[-1]
        if worst >= 9999:
            raise ValueError('result reaches the reset horizon')
        rows.append(Shift(worst, start, offer, stalls, misses, first, max(row)+worst_lag))

    def minima(field):
        target = min(getattr(rows[s], field) for s in eligible)
        return [s for s in eligible if getattr(rows[s], field) == target]

    return Report(p*repeats, rows, minima('worst'), minima('misses'), q*repeats)


def replay_job(read, write, commit, shift, launch, guarded=False):
    """Rotate each calendar into the local clock frame of a witness."""
    for mask in (read, write, commit):
        primitive(mask)
    if not 0 <= shift < len(write) or launch < 0:
        raise ValueError('invalid shift or launch')
    cfg = job(rotate(read, launch), rotate(write, launch+shift), guarded)
    return dict(cfg, commit=rotate(commit, launch))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--read', default='110010000101')
    cli.add_argument('--write', default='001001101100')
    cli.add_argument('--commit', default='00100000')
    cli.add_argument('--deadline', type=int, default=101)
    cli.add_argument('--cap', type=int)
    cli.add_argument('--commit-mode', choices=['immediate','observed'], default='immediate')
    cli.add_argument('--guarded', action='store_true')
    args = cli.parse_args()
    try:
        primitive(args.commit)
        grid = solve(args.read, args.write, guarded=args.guarded, complete=True)
        report = project(grid, args.commit, args.deadline, args.cap, commit_mode=args.commit_mode)
    except ValueError as error:
        cli.error(str(error))
    print('base C++ runs', grid.calls, 'launches per shift', report.period)
    print('shift req-bound first-period loose worst launch offer stalls misses')
    for i, r in enumerate(report.shifts):
        print(i, grid.bounds[i], r.first_period, r.loose, r.worst, r.launch,
              r.offered, r.stalls, r.misses)
    print('minimax shifts', *report.best)
    print('fewest misses', *report.fewest_misses)
