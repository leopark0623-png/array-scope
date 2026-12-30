"""Replay a finite gap capture and optimize the placement of equal pauses."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.phase_chain import flight
from examples.phase_gaps import PERIOD, page_data, validate


def table():
    rows = json.loads(page_data('phase-gaps.html'))
    validate(rows)
    return rows


def integer(value, lo, hi, name):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f'{name} must be an integer in [{lo}, {hi}]')


def contract(start, jobs, delayed):
    integer(start, 0, PERIOD-1, 'phase')
    integer(jobs, 1, 64, 'jobs')
    if type(delayed) is not bool:
        raise ValueError('delayed must be boolean')


def capture(text):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError('duplicate field')
        return obj
    obj = json.loads(text, object_pairs_hook=unique)
    if type(obj) is not dict or set(obj) != {'start', 'jobs', 'gaps'}:
        raise ValueError('expected exactly start, jobs and gaps')
    check_gaps(**obj)
    return obj


def check_gaps(start, jobs, gaps):
    contract(start, jobs, False)
    if type(gaps) is not list or len(gaps) != jobs-1:
        raise ValueError('need one gap per boundary')
    for gap in gaps:
        integer(gap, 0, 65535, 'gap')


def replay(rows, start, jobs, gaps, delayed, direct=False):
    """Return the last occupied edge of each job in absolute coordinates."""
    check_gaps(start, jobs, gaps)
    contract(start, jobs, delayed)
    commits = []
    now = start
    for j, gap in enumerate([0, *gaps]):
        now += gap
        setup = delayed and j == 0
        length = rows[now % PERIOD][3 if setup else 1]
        if direct:
            actual = flight(now, 8 if setup else 0, 'progress', True)
            observed = actual['transaction']['commit_cycle'] + 1
            if observed != length:
                raise AssertionError((j+1, now, observed, length))
        now += length
        commits.append(now-1)
    return commits


@dataclass(frozen=True)
class Plan:
    clocks: int
    after: tuple
    ways: int
    peak: int


def best(rows, start, jobs, delayed, budget, width):
    """Find the fastest schedule with exactly budget distinct pauses."""
    contract(start, jobs, delayed)
    integer(budget, 0, jobs-1, 'budget')
    integer(width, 1, 65535, 'width')
    first = rows[start][3 if delayed else 1]
    states = {((start+first) % PERIOD, 0): (first, (), 1)}
    peak = 1
    for j in range(1, jobs):
        nxt = {}
        for (phase, used), (elapsed, where, ways) in states.items():
            for take in (0, 1):
                if not 0 <= budget-used-take <= jobs-1-j:
                    continue
                gap = width*take
                t = elapsed + gap + rows[(phase+gap) % PERIOD][1]
                key = ((start+t) % PERIOD, used+take)
                path = where+(j,) if take else where
                old = nxt.get(key)
                if old is None or t < old[0]:
                    nxt[key] = t, path, ways
                elif t == old[0]:
                    nxt[key] = t, min(path, old[1]), ways+old[2]
        states = nxt
        peak = max(peak, len(states))
    # Equal final times have equal phase and all have spent the budget.
    return Plan(*min(states.values()), peak)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--direct', action='store_true', help='check each job with build/flight')
    args = parser.parse_args()
    rows = table()
    try:
        obj = capture(args.file.read_text(encoding='utf8'))
    except (OSError, ValueError, RecursionError) as err:
        parser.error(str(err))
    widths = {g for g in obj['gaps'] if g}
    for delayed in (False, True):
        commits = replay(rows, **obj, delayed=delayed, direct=args.direct)
        total = commits[-1]+1-obj['start']
        result = dict(policy='delayed' if delayed else 'warm', clocks=total, commits=commits)
        if len(widths) == 1:
            width = next(iter(widths))
            plan = best(rows, obj['start'], obj['jobs'], delayed, obj['gaps'].count(width), width)
            gaps = [width if j in plan.after else 0 for j in range(1, obj['jobs'])]
            ends = replay(rows, obj['start'], obj['jobs'], gaps, delayed, args.direct)
            if ends[-1]+1-obj['start'] != plan.clocks:
                raise AssertionError('bad witness')
            result.update(optimum=vars(plan), saved=total-plan.clocks)
        print(json.dumps(result))


if __name__ == '__main__':
    main()
