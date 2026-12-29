"""Compare compiled selector images with exhaustive decisions on fixed C++ traces."""
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.plan_check import PROFILES, observe, require
from rom_plan import frontier


def exhaustive(histories, costs):
    """Enumerate branch sets on the seven possible internal heap positions."""
    best = [float('inf')] * 8
    count = 0
    for mask in range(128):
        branches = {i for i in range(7) if mask & (1 << i)}
        if any(i and (i-1)//2 not in branches for i in branches):
            continue
        reached, paths = set(), []
        for history in histories:
            index, t = 0, 0
            while index in branches:
                reached.add(index)
                index = 2*index + 1 + int(history[t])
                t += 1
            paths.append((index, t))
        if reached != branches:
            continue  # Empty subtrees must reject immediately.
        leaves = sorted({index for index, _ in paths})
        for actions in product((0, 1), repeat=len(leaves)):
            table = dict(zip(leaves, actions))
            score = max(row[t][table[index]] for row, (index, t) in zip(costs, paths))
            # Every full binary tree with B branches has B+1 terminals.
            best[len(branches)] = min(best[len(branches)], score)
            count += 1
    return [min(best[:cap]) for cap in range(1, 9)], count


def compare(d, k, p):
    phases = [replace(p, response=p.response[i:]+p.response[:i]) for i in range(len(p.response))]
    histories, costs, baseline = [], [], []
    for q in phases:
        history, by_time = '', []
        for t in range(4):
            pair = []
            for action in ('row', 'column'):
                bits = []
                pair.append(observe(d, k, q, action, samples=t, recorded=bits, decision_delay=1)[0])
                require(''.join(bits).startswith(history) and len(bits)==t, 'history changed')
                history = ''.join(bits)
            by_time.append(pair)
        histories.append(history)
        costs.append(by_time)
        baseline.append([observe(d, k, q, a)[0] for a in ('row', 'column')])
    direct = min(max(column) for column in zip(*baseline))
    best, count = exhaustive(histories, costs)
    options = frontier(d, k, p)
    records = []
    for x in options:
        tree = x.tree
        image = tree.image()
        dense = tree.image(True)
        require(len(dense)==(2*tree.leaves-1)*(tree.leaves+1).bit_length(), 'bad dense size')
        leaves = list(tree.terminals())
        require(len(leaves)==tree.leaves, 'bad leaf count')
        require(len(image)==(2*tree.leaves-1)*(2+(tree.leaves-1).bit_length()), 'bad image size')
        for prefix, code in leaves:
            require((code=='!') == (not any(h.startswith(prefix) for h in histories)),
                    'incorrect reject terminal')
        cycles = []
        for q, history, row in zip(phases, histories, costs):
            prefix, action = tree.select(history)
            seen = []
            run = observe(d, k, q, action, samples=len(prefix), recorded=seen,
                          decision_delay=1, program=image, rom=True)
            require(''.join(seen)==prefix and run[0]==row[len(prefix)][int(action=='column')],
                    'ROM replay diverged')
            compact = observe(d, k, q, action, samples=len(prefix), decision_delay=1,
                              program=dense, rom='dense')
            require(compact == run, 'dense controller diverged')
            cycles.append(run[0])
        require(max(cycles)==x.worst, 'bad ROM timing bound')
        records.append(dict(leaves=tree.leaves, image=image, dense=dense, rules=leaves, cycles=cycles))
    for cap in range(1, 9):
        limited = frontier(d, k, p, limit=cap)[-1]
        pick = [x for x in options if x.tree.leaves <= cap][-1]
        require(limited==pick and limited.worst==best[cap-1], 'not optimal at cap '+str(cap))
    return dict(d=d, k=k, mask=p.response, direct=direct, baseline=baseline,
                best=best, count=count, records=records)


def sweep():
    stats, cases = Counter(), []
    for d, k, i in product(range(2, 7), range(1, 7), range(4)):
        case = compare(d, k, PROFILES[i])
        phases = len(case['mask'])
        records = case['records']
        stats.update(dict(groups=1, fixed=10*phases, replays=len(records)*phases,
                          images=len(records), candidates=case['count'],
                          rejects=sum(code=='!' for r in records for _, code in r['rules'])))
        stats['need'+str(records[-1]['leaves'])] += 1
        for cap, cost in enumerate(case['best'], 1):
            stats['sum'+str(cap)] += cost
            stats['bypass'+str(cap)] += min(cost, case['direct'])
        for field in ('image','dense'):
            fit = [r for r in records if len(r[field])<=64][-1]
            stats[field+'64'] += max(fit['cycles'])
            stats[field+'penalty'] += max(fit['cycles']) > case['best'][-1]
        if (d,k,i) in ((4,5,2),(5,1,3),(3,1,3)) or len(records)>=3 or records[-1]['leaves']>=7:
            cases.append(case)
    cases.sort(key=lambda c: (c['d'], c['k'], c['mask']) != (4,5,'10001'))
    return stats, cases


if __name__=='__main__':
    stats, cases = sweep()
    expected = {'bypass1': 48831,
     'bypass2': 48827,
     'bypass3': 48807,
     'bypass4': 48741,
     'bypass5': 48689,
     'bypass6': 48655,
     'bypass7': 48641,
     'bypass8': 48641,
     'candidates': 31920,
     'dense64': 48710,
     'densepenalty': 0,
     'fixed': 4800,
     'groups': 120,
     'image64': 48724,
     'imagepenalty': 3,
     'images': 179,
     'need1': 71,
     'need2': 17,
     'need3': 5,
     'need4': 9,
     'need5': 12,
     'need6': 3,
     'need7': 3,
     'rejects': 27,
     'replays': 724,
     'sum1': 49005,
     'sum2': 48952,
     'sum3': 48916,
     'sum4': 48822,
     'sum5': 48758,
     'sum6': 48724,
     'sum7': 48710,
     'sum8': 48710}
    require(dict(stats)==expected, 'ROM sweep totals changed: '+str(stats))
    print(dict(stats), flush=True)
    print('Replay counts are per encoding.')
    print('examples', len(cases))
    page = ROOT/'selector-rom.html'
    before, after = page.read_text().split('const cases=')
    generated = before+'const cases='+json.dumps(cases,separators=(',',':'))+';'+after.split(';',1)[1]
    if sys.argv[1:]==['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv)==1 and page.read_text()==generated, 'stale ROM demo')
