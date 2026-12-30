"""Reference for a constant bank delay and two cancelled scalar grants."""
from collections import Counter
from itertools import islice
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from examples.free_slot import BATCH, RULES, launch, masks, require


def predict(mask, delay, rule, registered):
    if (not isinstance(mask, str) or not 1 <= len(mask) <= 64 or
            '1' not in mask or set(mask) - set('01') or
            type(delay) is not int or not 1 <= delay <= 64 or rule not in RULES):
        raise ValueError('invalid READY, fixed latency or refill rule')
    a, b, loaded = launch(mask)

    def pulse(t):
        while mask[t % len(mask)] == '0':
            t += 1
        return t

    # Equal bank delays force issue order, including across both resets.
    drop_a = pulse(max(a + delay, a + 2))
    if drop_a == b + 1:
        drop_a = pulse(b + 2)
    drop_b = pulse(max(drop_a + 1, b + 2, b + delay))
    release = drop_a if rule == 'first' else drop_b
    eligible = max(b + 2, release + int(registered))
    issue = max(loaded, eligible)
    accept = pulse(max(drop_b + 1, issue + delay))
    store = 3 * ((accept + 1) // 3) + 2
    commit = 2 * ((store + 1) // 2) + 1
    peak = 1 + int(drop_a > b or drop_b > issue)
    return (eligible if registered else -1, issue, accept, commit, commit,
            peak, a, drop_a, b, drop_b)


def sweep():
    data = ((mask, delay, *launch(mask)[:2]) for _, mask in masks() for delay in range(1,65))
    counts = {rule: Counter() for rule in RULES}
    while cases := list(islice(data, 2048)):
        payload = ''.join(f'{mask} {delay} {a} {b}\n' for mask,delay,a,b in cases)
        result = subprocess.check_output([BATCH, '--fixed'], input=payload, text=True, timeout=120)
        lines = result.splitlines()
        require(len(lines) == 4 * len(cases), 'unexpected batch length')
        rows = iter(lines)
        for mask,delay,_,_ in cases:
            for rule in RULES:
                direct,registered = pair = [tuple(map(int,next(rows).split())) for _ in range(2)]
                for flag,row in enumerate(pair):
                    expected = predict(mask,delay,rule,flag)
                    require(row == expected, (mask,delay,rule,flag,row,expected))
                require(all(direct[i] <= registered[i] for i in (1,2,3)), 'unexpected inversion')
                c = counts[rule]
                c['pairs'] += 1
                for i,key in enumerate(('grant','accept','commit'), 1):
                    c[key] += int(registered[i] > direct[i])
                c['max'] = max(c['max'], registered[3] - direct[3])
    for rule,c in counts.items():
        require(c['pairs'] == 162944, 'incomplete scalar comparison')
        print(rule, dict(c))
    expected = {'first': (138718,11578,7053,34), 'all': (157910,16454,10799,66)}
    for rule,c in counts.items():
        require(tuple(c[k] for k in ('grant','accept','commit','max')) == expected[rule],
                'fixed-delay summary changed')
    return counts


if __name__ == '__main__':
    sweep()
