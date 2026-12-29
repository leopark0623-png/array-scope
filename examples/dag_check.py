"""Cross-check exact DAG search with heap enumeration over fixed C++ traces."""
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dag_plan import candidates, frontier, compile_dag
from examples.plan_check import PROFILES, observe, require
from rom_plan import frontier as tree_frontier


def exhaustive(histories, costs):
    # Enumerate branch masks independently of the planner's recursive splits.
    best = [{}, {}]
    count = 0
    for mask in range(128):
        paths, used = [], 0
        for h in histories:
            j = t = 0
            while mask & (1 << j):
                used |= 1 << j
                j = 2*j + 1 + int(h[t])
                t += 1
            paths.append((j, t))
        if used != mask:
            continue
        ends = sorted({j for j,_ in paths})
        for actions in product('RC', repeat=len(ends)):
            count += 1
            labels = dict(zip(ends,actions))
            score = max(row[t][int(labels[j]=='C')] for row,(j,t) in zip(costs,paths))
            # A prefix-free structural signature makes equality independent of IDs.
            signatures = []
            for j in reversed(range(7)):
                if mask & (1 << j):
                    labels[j] = '?' + labels.get(2*j+1,'!') + labels.get(2*j+2,'!')
                    signatures.append(labels[j])
            for table,n in zip(best, (len(signatures),len(set(signatures)))):
                width = [0,2,3,3,3,3,4,4][n]
                size = 2*n*width if n else 2
                table[size] = min(score, table.get(size, score))
    return best, count


def inspect(side, k, p, stats):
    phases = [replace(p,response=p.response[i:]+p.response[:i]) for i in range(len(p.response))]
    histories, costs = [], []
    for q in phases:
        row = []
        for t in range(4):
            pair = []
            for action in ('row','column'):
                seen = []
                pair.append(observe(side,k,q,action,samples=t,decision_delay=1,recorded=seen)[0])
                if t==3 and action=='row':
                    histories.append(''.join(seen))
            row.append(pair)
        costs.append(row)
    tables, count = exhaustive(histories, costs)
    choices = list(candidates(side,k,p))
    require(count==len(choices), 'missing policy')
    stats.update(groups=1, policies=count, fixed=8*len(phases))
    shared = frontier(choices)
    plain = frontier(choices,False)
    old = frontier(tree_frontier(side,k,p))

    def pick(plans, cap):
        return [x for x in plans if x[1].size<=cap][-1]

    for cap in range(2,57):
        for plans, table in zip((plain,shared),tables):
            require(pick(plans,cap)[0].worst==min(v for b,v in table.items() if b<=cap),
                    'wrong optimum')
    for key, control in [('sharing',plain),('search',old)]:
        if any(pick(shared,b)[0].worst < pick(control,b)[0].worst for b in range(2,57)):
            stats[key] += 1

    def replay(plan):
        x, program = plan
        records = []
        for q, history, row in zip(phases,histories,costs):
            prefix, action = x.tree.select(history)
            seen = []
            result = observe(side,k,q,action,samples=len(prefix),decision_delay=1,
                             recorded=seen,program=program.bits,rom='dag')
            require(''.join(seen)==prefix and result[0]==row[len(prefix)][int(action=='column')],
                    'DAG replay differs')
            stats['replays'] += 1
            records.append([q.response,prefix,action[0].upper(),result[0]])
        require(max(r[-1] for r in records)==x.worst,'bad bound')
        return dict(bits=program.bits, nodes=program.nodes, runs=records, worst=x.worst,
                    rules=list(x.tree.terminals()), dense=len(x.tree.image(True)),
                    unshared=compile_dag(x.tree,False).size)

    # Replay each distinct image once per group, including both controls.
    reports = {}
    for plans in (shared,plain,old):
        for plan in plans:
            if plan[1].bits not in reports:
                reports[plan[1].bits] = replay(plan)
    return dict(side=side,k=k,mask=p.response,
                plans=[[reports[r.bits] for _,r in plans] for plans in (plain,old,shared)])


def sweep():
    stats, data = Counter(), []
    for d,k,i in product(range(2,7),range(1,7),range(4)):
        case = inspect(d,k,PROFILES[i],stats)
        if i==2 and (d,k) in ((2,2),(6,1),(6,2),(4,5)):
            data.append(case)
    return stats, data


if __name__=='__main__':
    stats, data = sweep()
    require(dict(stats)==dict(groups=120,policies=31920,fixed=3840,replays=829,
                              sharing=3,search=2), 'DAG regression '+str(stats))
    print(dict(stats), flush=True)
    page = ROOT/'selector-dag.html'
    before, after = page.read_text().split('const cases=')
    generated = before+'const cases='+json.dumps(data,separators=(',',':'))+';'+after.split(';',1)[1]
    if sys.argv[1:]==['--write']:
        page.write_text(generated)
    else:
        require(sys.argv[1:]==[] and page.read_text()==generated, 'stale graph example')
