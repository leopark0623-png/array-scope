"""Enumerate stopping times from C++ traces independently of the policy solver."""
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.plan_check import PROFILES, observe, require
from ready_plan import plan, estimate


def exhaustive(rows, budget):
    """Try every assignment of launch times to phases, discarding lookahead."""
    times = range(budget + 1)
    fixed = {}
    best = float('inf')
    for delays in product(times, repeat=len(rows)):
        bins = {}
        for i, t in enumerate(delays):
            prefix = rows[i]['bits'][:t]
            # Stopping at this prefix commits every phase sharing it.
            if any(u != t and r['bits'].startswith(prefix)
                   for u, r in zip(delays, rows)):
                break
            bins.setdefault(prefix, []).append(rows[i]['costs'][t])
        else:
            # Each bin must use a common action. Evaluate both actions.
            worst = 0
            for pairs in bins.values():
                row, column = zip(*pairs)
                worst = max(worst, min(max(row), max(column)))
            best = min(best, worst)
            if len(set(delays)) == 1:
                fixed[delays[0]] = worst
    blind = min(max(r['costs'][t][a] for r in rows) for t in times for a in (0, 1))
    return [fixed[0], blind, min(fixed.values()), best, fixed[budget]]


def check(d, k, profile, budget=3, *, decision_delay=0):
    result = plan(d, k, profile, budget, decision_delay=decision_delay)
    rows = []
    for offset in range(len(profile.response)):
        bits = profile.response[offset:] + profile.response[:offset]
        q = replace(profile, response=bits)
        costs, history = [], ''
        for t in range(budget + 1):
            pair = []
            for action in ('row', 'column'):
                capture = []
                actual = observe(d, k, q, action, samples=t, recorded=capture,
                                 decision_delay=decision_delay)
                require(actual == estimate(d, k, action, q, samples=t, decision_delay=decision_delay),
                        'cost mismatch')
                obs = ''.join(capture)
                require(obs.startswith(history) and len(obs) == t, 'inconsistent history')
                history = obs
                pair.append(actual[0])
            costs.append(pair)
        prefix, action = result.adaptive.select(history)
        elapsed = costs[len(prefix)][int(action == 'column')]
        rows.append(dict(mask=bits, bits=history, costs=costs, prefix=prefix,
                         action=action, elapsed=elapsed))
    scores = exhaustive(rows, budget)
    require(scores == [result.immediate.worst, result.blind[0], result.fixed[0],
                       result.adaptive.worst, result.forced], 'suboptimal policy')
    require(scores[3] == max(r['elapsed'] for r in rows), 'unattained bound')
    return dict(d=d, k=k, profile=profile.__dict__, scores=scores, rows=rows)


if __name__ == '__main__':
    totals, captures = Counter(), []
    for d, k, i in product(range(2, 7), range(1, 7), range(4)):
        case = check(d, k, PROFILES[i])
        now, blind, fixed, adaptive, forced = case['scores']
        totals.update(dict(groups=1, runs=len(case['rows'])*8, now=now, blind=blind,
                           fixed=fixed, adaptive=adaptive, forced=forced,
                           wait_gain=blind < now, bit_gain=fixed < blind,
                           stop_gain=adaptive < fixed, forced_loss=forced > now,
                           overall=adaptive < now))
        totals['biggest'] = max(totals['biggest'], now-adaptive)
        if (d, k, i) in [(4, 5, 2), (3, 2, 2), (3, 1, 3), (5, 2, 3), (2, 1, 1)]:
            captures.append(case)
    print(dict(totals), flush=True)
    require(totals == dict(groups=120, runs=3840, now=48926, blind=48831, fixed=48771,
                           adaptive=48713, forced=49294, wait_gain=17, bit_gain=14,
                           stop_gain=10, forced_loss=77, overall=36, biggest=24),
            'sampling regression changed')
    captures.sort(key=lambda c: -c['scores'][0])
    data = json.dumps(captures, separators=(',', ':'))
    page = ROOT/'ready.html'
    before, after = page.read_text().split('const cases=')
    generated = before + 'const cases=' + data + ';' + after.split(';', 1)[1]
    if sys.argv[1:] == ['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv) == 1 and generated == page.read_text(), 'stale READY demo')
