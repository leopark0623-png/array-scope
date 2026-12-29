"""Replay both extrema for every controller on both alignments."""
import argparse
import json
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from examples.launch_risk_check import JOBS
from read_phase import combine, frontier, replay, require, study, registered_scores, profile, observe


def counterexample():
    """Keep every input and both absolute changes fixed across four controllers."""
    runs = []
    for mask,delay,gate,paid,count in [(0,1,False,False,0),(3,2,True,False,1),
                                       (3,2,True,True,2),(0,3,True,True,0)]:
        seen,packets,detail = [],[],{}
        end,n,_ = observe(4,3,profile(0,4),'row',start_mask=mask,decision_delay=delay,
                          read_bypass=gate,registered=paid,gap=(1,1),samples=count,
                          recorded=seen,packet_log=packets,detail=detail,
                          latency_step=(300,1),latency_step2=(342,1))
        require(n==len(packets)==39,'missing packet')
        runs.append(dict(end=end,bits=''.join(seen),first=detail['read'],packets=packets))
    require([(x['end'],x['bits'],x['first']) for x in runs]==
            [(424,'',2),(470,'1',4),(506,'00',8),(470,'',6)],'changed counterexample')
    return runs


def check(d,k,job):
    tables,scores = study(d,k,job,registered=True)
    runs = 0
    demo = dict(reuse=[])
    trained = {r[2:] for r in frontier(scores['10'].values())}
    for bypass in (False,True):
        combined = list(combine(scores,bypass))
        for rule in combined:
            local = []
            for read,rows in tables.items():
                cases = replay(d,k,job,read,rows,rule[2:],bypass)
                runs += 4
                values = cases['finish']['value'],max(0,cases['loss']['value'])
                active = (0,1) if bypass and read=='01' else rule[2:]
                require(values==scores[read][active][:2],'incorrect local bound')
                if not bypass and read=='01' and rule[2:] in trained:
                    demo['reuse'].append(dict(key=rule[2:],bounds=values,case=cases['loss']))
                local.append(values)
            require(tuple(map(max,zip(*local)))==rule[:2],'incorrect global bound')
        demo['bypass' if bypass else 'shared'] = frontier(combined)
        print(d,k,job,'bypass' if bypass else 'shared',frontier(combined),flush=True)

    # Can an independent choice of any two rules improve these points?
    # This equality is specific to the listed workloads and timing model.
    ideal = {(max(a.finish,b.finish),max(a.loss,b.loss))
             for a,b in product(scores['10'].values(),scores['01'].values())}
    best = {p for p in ideal if not any(q!=p and q[0]<=p[0] and q[1]<=p[1] for q in ideal)}
    require(best=={r[:2] for r in frontier(combined)},'bypass misses a phase-aware point')
    paid = registered_scores(tables)
    candidates = list(combine(paid,True))
    demo['registered'] = frontier(candidates)
    for rule in candidates:
        for read,rows in tables.items():
            cases = replay(d,k,job,read,rows,rule[2:],True,registered=True)
            active = (0,1) if read=='01' else rule[2:]
            require((cases['finish']['value'],max(0,cases['loss']['value']))==
                    paid[read][active][:2],'registered trace mismatch')
            runs += 4
    print('registered',demo['registered'],flush=True)
    print(runs,'C++ runs and',len(scores['10'])*len(scores['01']),'independent choices',flush=True)
    return demo


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    data = json.dumps([check(*job) for job in JOBS],separators=(',',':'))
    traces = json.dumps(counterexample(),separators=(',',':'))
    path = Path(__file__).resolve().parents[1]/'launch-risk.html'
    before,after = path.read_text().split('const phases=')
    generated = before+'const phases='+data+';'+after.split(';',1)[1]
    before,after = generated.split('const exampleRuns=')
    generated = before+'const exampleRuns='+traces+';'+after.split(';',1)[1]
    if args.write:
        path.write_text(generated)
    else:
        require(generated==path.read_text(),'stale read phase comparison')
