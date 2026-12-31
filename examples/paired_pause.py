"""Compare three timestamp policies at a common decision deadline."""
import argparse
from itertools import product
from math import comb
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.pause_feedback import FIXED, PERIOD, contract, flight, integer, scenarios, table

MODES = ('first', 'second', 'pair')
ERRORS = range(-2, 3)


def compile_plans(rows, mode):
    source = '2\n'+''.join(f'{r[1]} {r[3]}\n' for r in rows)
    lines = subprocess.check_output([ROOT/'build/compile-feedback', mode],
                                    input=source, text=True).splitlines()
    plans = {}
    for line in lines[1:]:
        key, a, b, c = map(int, line.split())
        if mode == 'pair':
            key = divmod(key, 8192)
        if key in plans or not 3 <= a < b < c <= 63:
            raise ValueError('invalid plan')
        plans[key] = a, b, c
    return int(lines[0]), plans


def packed(first, second, pair):
    if (sorted(first) != list(range(109, 122)) or sorted(second) != list(range(110, 121))
            or not set(pair) <= set(product(first, second))):
        raise ValueError('controller range changed')
    lines = ['// Generated with python3 examples/paired_pause.py --emit']
    def emit(dtype, name, values):
        lines.append(f'    inline static constexpr {dtype} {name}[] = {{')
        for i in range(0, len(values), 8):
            lines.append('        '+', '.join(map(str, values[i:i+8]))+',')
        lines.append('    };')
    for name, plans in [('firstPlans', first), ('secondPlans', second)]:
        emit('Triple', name, ['{%d,%d,%d}' % plans[i] for i in sorted(plans)])
    masks, offsets, codes = [], [], []
    for x in sorted(first):
        offsets.append(len(codes))
        masks.append(sum(1 << (y-110) for y in second if (x,y) in pair))
        for y in sorted(second):
            if (x,y) in pair:
                codes.append(sum(comb(j-3,k) for k,j in enumerate(pair[x,y], 1)))
    emit('std::uint16_t', 'masks', masks)
    emit('std::uint8_t', 'offsets', offsets)
    emit('std::uint16_t', 'codes', codes)
    return '\n'.join(lines)+'\n'


def controller(requests, *, compare=False):
    source = ''.join(f'{t} {u}\n' for t,u in requests)
    command = [ROOT/'build/paired-pause']
    if compare:
        command.append('--compare')
    lines = subprocess.check_output(command, input=source,
                                    text=True).splitlines()
    if len(lines) != len(requests):
        raise ValueError('response count')
    for line in lines:
        v = list(map(int, line.split()))
        plans = tuple(tuple(v[i:i+3]) for i in (0,3,6))
        if len(v) != 9 or any(not 3 <= a < b < c < 64 for a,b,c in plans):
            raise ValueError('invalid controller response')
        yield plans


def sweep(rows):
    cases = []
    for p, delayed, t, lower in scenarios(rows):
        u = rows[(p+t) % PERIOD][1]
        for e,f in product(ERRORS, repeat=2):
            cases.append((p, delayed, e, f, t+e, u+f, lower))
    requests = sorted({r[4:6] for r in cases})
    decisions = dict(zip(requests, controller(requests)))
    cache = {}
    for p, delayed, e, f, t, u, lower in cases:
        losses = []
        for plan in (*decisions[t,u], FIXED):
            key = p, delayed, plan
            if key not in cache:
                now = p+rows[p][3 if delayed else 1]
                for j in range(1,64):
                    if j in plan:
                        now += 2
                    now += rows[now % PERIOD][1]
                cache[key] = now-p-lower
            losses.append(cache[key])
        yield p, delayed, e, f, tuple(losses)


def direct(rows, start, delayed, e, f):
    contract(start, 64, delayed)
    for err in (e,f):
        integer(err, -2, 2, 'sensor offset')

    def job(now, cold=False):
        t = len(flight(now, 8 if cold else 0, 'progress', True)['trace'])
        if t != rows[now % PERIOD][3 if cold else 1]:
            raise AssertionError((now, cold, t))
        return t

    t = job(start, delayed)
    u = job(start+t)
    plans = next(controller([(t+e,u+f)]))
    lower = next(v for p,d,_,v in scenarios(rows) if (p,d) == (start,delayed))
    report = {}
    for label, plan in zip((*MODES, 'fixed'), (*plans, FIXED)):
        now = start+t+u
        for j in range(2,64):
            if j in plan:
                now += 2
            now += job(now)
        report[label] = plan, now-start, now-start-lower
    return (t,u), report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emit', action='store_true')
    parser.add_argument('--start', type=int, default=1796)
    parser.add_argument('--warm', action='store_true')
    parser.add_argument('--errors', nargs=2, type=int, choices=ERRORS, default=(0,0))
    args = parser.parse_args()
    rows = table()
    if args.emit:
        print(packed(*(compile_plans(rows, m)[1] for m in MODES)), end='')
    else:
        results = list(sweep(rows))
        print('policy, nominal mean, equal-weight error mean, worst excess clocks')
        for i, name in enumerate((*MODES,'fixed')):
            clean = [r[i] for _,_,e,f,r in results if e == f == 0]
            all_errors = [r[i] for *_,r in results]
            print(name, round(sum(clean)/len(clean), 3),
                  round(sum(all_errors)/len(all_errors), 3), max(all_errors))
        times, replay = direct(rows, args.start, not args.warm, *args.errors)
        print('true durations', *times, 'offsets', *args.errors)
        for name, result in replay.items():
            print(name, *result)
