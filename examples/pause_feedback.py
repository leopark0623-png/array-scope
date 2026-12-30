"""Audit first-job feedback and replay a sensor boundary using real C++ jobs."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.finite_schedule import PERIOD, best, contract, flight, integer, table

FIXED = (17, 32, 51)


def compile_table(rows, bound):
    source = str(bound)+'\n'+''.join(f'{r[1]} {r[3]}\n' for r in rows)
    output = subprocess.check_output([ROOT/'build/compile-feedback'], input=source, text=True)
    cap, *lines = output.splitlines()
    plans = {}
    for line in lines:
        key, a, b, c = map(int, line.split())
        if key in plans or not 2 <= a < b < c < 64:
            raise ValueError('bad compiled table')
        plans[key] = (a, b, c)
    return int(cap), plans


def controller(requests):
    source = ''.join(f'{bound} {duration}\n' for bound, duration in requests)
    output = subprocess.check_output([ROOT/'build/pause-feedback'], input=source, text=True)
    masks = list(map(int, output.splitlines()))
    if len(masks) != len(requests) or any(m & 1 or m.bit_count() != 3 or
                                          not 0 < m < 2**63 for m in masks):
        raise ValueError('bad controller output')
    return [tuple(i+1 for i in range(63) if mask >> i & 1) for mask in masks]


def ideal(rows):
    # Reverse recurrence for all remaining warm jobs with exactly k pauses.
    # The clairvoyant baseline can also pause after job one.
    layer = [[0]*PERIOD]
    for remaining in range(1, 64):
        nxt = []
        for k in range(min(remaining, 3)+1):
            costs = []
            for gap in (0, 2):
                left = k-gap//2
                if not 0 <= left < len(layer):
                    continue
                times = [gap+rows[(p+gap) % PERIOD][1] for p in range(PERIOD)]
                costs.append([t+layer[left][(p+t) % PERIOD] for p, t in enumerate(times)])
            nxt.append(costs[0] if len(costs) == 1 else list(map(min, *costs)))
        layer = nxt
    return layer[3]


def scenarios(rows):
    suffix = ideal(rows)
    for p, row in enumerate(rows):
        for col in (1, 3):
            t = row[col]
            yield p, col == 3, t, t+suffix[(p+t) % PERIOD]


def losses(rows, bound):
    # Match every row to the compiled C++ controller using only a timestamp.
    cases = list(scenarios(rows))
    calls = [(bound, t+e) for _, _, t, _ in cases for e in range(-2, 3)]
    answers = iter(controller(calls))
    for p, delayed, first, lower in cases:
        def regret(plan):
            t = first
            for j in range(1, 64):
                if j in plan:
                    t += 2
                t += rows[(p+t) % PERIOD][1]
            return t-lower
        fixed = regret(FIXED)
        for error in range(-2, 3):
            plan = next(answers)
            yield p, delayed, first, error, plan, regret(plan), fixed


def direct(rows, start, delayed, error):
    contract(start, 64, delayed)
    integer(error, -2, 2, 'sensor offset')
    first = len(flight(start, 8 if delayed else 0, 'progress', True)['trace'])
    if first != rows[start][3 if delayed else 1]:
        raise AssertionError('first flight differs from table')
    # Neither start nor setup crosses this process boundary.
    nominal, tolerant = controller([(b, first+error) for b in (0, 2)])
    optimum = best(rows, start, 64, delayed, 3, 2)
    report = {}
    for name, plan in [('exact', nominal), ('tolerant', tolerant),
                       ('fixed', FIXED), ('ideal', optimum.after)]:
        now = start+first
        for j in range(1, 64):
            if j in plan:
                now += 2
            length = len(flight(now, 0, 'progress', True)['trace'])
            if length != rows[now % PERIOD][1]:
                raise AssertionError((name, j, now))
            now += length
        report[name] = (plan, now-start, now-start-optimum.clocks)
    if report['ideal'][2] != 0:
        raise AssertionError('bad ideal schedule')
    return first, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=1262)
    parser.add_argument('--warm', action='store_true')
    parser.add_argument('--error', type=int, choices=range(-2, 3), default=2)
    args = parser.parse_args()
    data = table()
    for bound in (0, 2):
        cap, plans = compile_table(data, bound)
        observed = list(losses(data, bound))
        clean = [r[5] for r in observed if r[3] == 0]
        print('bound, entries, cap, clean mean, worst under ±2',
              bound, len(plans), cap, round(sum(clean)/len(clean), 2),
              max(r[5] for r in observed))
    duration, results = direct(data, args.start, not args.warm, args.error)
    print('first, measured', duration, duration+args.error)
    for label, values in results.items():
        print(label, *values)
