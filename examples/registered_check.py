"""Replay a zero-delay tree through a registered selector, then replan."""
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.ready_check import check, PROFILES, observe, plan, require, estimate


def replay(d, k, q, tree, bits, delay, gated=False):
    prefix, action = tree.select(bits)
    capture, detail = [], {}
    run = observe(d, k, q, action, samples=len(prefix), recorded=capture,
                  decision_delay=delay, valid_only=gated, program=tree.program(), detail=detail)
    require(''.join(capture) == prefix, 'wrong leaf reached')
    require(run == estimate(d, k, action, q, samples=len(prefix), decision_delay=delay),
            'selected trace disagrees with estimate')
    return dict(detail, prefix=prefix, action=action, cycles=run[0], ends=run[2])


def experiment(d, k, p, delay=1, budget=3):
    # The exhaustive reference uses fixed launches at every possible depth.
    reference = check(d, k, p, budget, decision_delay=delay)
    old = plan(d, k, p, budget)
    tuned = plan(d, k, p, budget, decision_delay=delay)
    gated = plan(d, k, p, budget, decision_delay=delay, valid_only=True)
    require(gated.adaptive.worst == reference['scores'][1], 'idle samples revealed information')
    rows = []
    for row in reference['rows']:
        q = replace(p, response=row['mask'])
        bits = row['bits']
        results = [
            replay(d, k, q, old.immediate, bits, 0),
            replay(d, k, q, old.adaptive, bits, 0),
            replay(d, k, q, tuned.immediate, bits, delay),
            replay(d, k, q, old.adaptive, bits, delay),
            replay(d, k, q, tuned.adaptive, bits, delay),
            replay(d, k, q, gated.adaptive, 'x' * budget, delay, True),
        ]
        for result in results[2:]:
            expected = row['costs'][len(result['prefix'])][int(result['action']=='column')]
            require(result['cycles'] == expected, 'fixed and table launch differ')
        rows.append(dict(mask=row['mask'], results=results))
    worst = [max(r['cycles'] for r in group) for group in zip(*(row['results'] for row in rows))]
    require(worst == [old.immediate.worst, old.adaptive.worst, tuned.immediate.worst,
                      worst[3], tuned.adaptive.worst, gated.adaptive.worst], 'unattained bound')
    require(worst[4] <= worst[3], 'replay beats optimum')
    return dict(d=d, k=k, profile=p.__dict__, delay=delay, rows=rows, worst=worst,
                programs=[t.program() for t in (old.immediate, old.adaptive, tuned.immediate,
                                               old.adaptive, tuned.adaptive, gated.adaptive)])


def sweep():
    totals, cases = Counter(), []
    for d, k, i in product(range(2, 7), range(1, 7), range(4)):
        case = experiment(d, k, PROFILES[i])
        direct, ideal, immediate, reuse, tuned, gated = case['worst']
        phases = len(case['rows'])
        totals.update(dict(groups=1, phases=phases, direct=direct, ideal=ideal,
                           immediate=immediate, reuse=reuse, tuned=tuned, gated=gated,
                           better=tuned < reuse, harmful=reuse > immediate,
                           information=tuned < gated, win=tuned < direct,
                           loss=tuned > direct, overrun=reuse > ideal))
        if (d, k, i) in [(4, 5, 2), (3, 2, 2), (3, 1, 3)]:
            cases.append(case)
        for key, value in [('most_saved', reuse-tuned), ('largest_loss', tuned-direct)]:
            if key not in totals or value > totals[key]:
                totals[key] = value
                if key == 'most_saved':
                    saved = case
                else:
                    lost = case
    for case in (saved, lost):
        if case not in cases:
            cases.append(case)
    cases.sort(key=lambda c: (c['d'], c['k']) != (4, 5))
    return totals, cases


if __name__ == '__main__':
    totals, cases = sweep()
    print(dict(totals), flush=True)
    require(totals == dict(groups=120, phases=480, direct=48926, ideal=48713,
                           immediate=49005, reuse=49233, tuned=48710, gated=48912,
                           better=56, harmful=22, information=31, win=41, loss=18,
                           overrun=43, most_saved=32, largest_loss=12),
            'registered selection regression changed')
    for case in cases:
        print(case['d'], case['k'], case['profile']['response'], case['worst'])
    data = json.dumps(cases, separators=(',', ':'))
    page = ROOT/'selector.html'
    before, after = page.read_text().split('const cases=')
    generated = before + 'const cases=' + data + ';' + after.split(';', 1)[1]
    if sys.argv[1:] == ['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv) == 1 and generated == page.read_text(), 'stale selector demo')
