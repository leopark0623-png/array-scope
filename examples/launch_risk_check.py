"""Replay the deadline and slowdown witnesses for every timing rule."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from launch_risk import table, rules, frontier, outcomes, profile
from examples.latency_pair import observe, options, require
from corner_plan import estimate


JOBS = ((2,1,'row'),(2,3,'column'),(4,3,'row'))


def check(d,k,job):
    data = table(d,k,job)
    scores = rules(data)
    points = frontier(scores)
    demos = []
    for rule in scores:
        examples = []
        for q in (0,1):
            pair,i,g,bits = max(outcomes(rule.mask,rule.delay,data),key=lambda row:row[0][q].value)
            witness = pair[q]
            p = profile(witness.phase,i)
            timing = options(witness.cuts)
            logs,ends = [],[]
            for mask,delay,expected in [(0,1,''),(rule.mask,rule.delay,bits)]:
                log,seen = [],[]
                observed = observe(d,k,p,job,start_mask=mask,recorded=seen,decision_delay=delay,
                                   samples=len(expected),gap=tuple(map(int,g)),packet_log=log,**timing)
                wait = sum(int(x) for x in g[:max(0,len(expected)-1)])
                predicted = estimate(d,k,job,p,decision_delay=delay+len(expected)+wait,**timing)
                require(predicted==observed and ''.join(seen)==expected,'timing discrepancy')
                logs.append(log)
                ends.append(observed[0])
            delta = ends[1]-ends[0]
            require(ends[1]<=rule.finish and delta<=rule.loss,'counterexample exceeds bound')
            require((ends[1] if q==0 else delta)==witness.value,'witness did not reproduce')
            if rule in points:
                examples.append(dict(phase=witness.phase,ready=i,gap=g,bits=bits,
                                     cuts=witness.cuts,ends=ends,logs=logs))
        if rule in points:
            demos.append(dict(rule=rule,cases=examples))
    print(d,k,job,len(scores)*4,'C++ runs',points,flush=True)
    return dict(d=d,k=k,job=job,scores=scores,demos=demos)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='replace the offline traces')
    args = parser.parse_args()
    data = json.dumps([check(*job) for job in JOBS],separators=(',',':'))
    path = ROOT/'launch-risk.html'
    before,after = path.read_text().split('const data=')
    generated = before+'const data='+data+';'+after.split(';',1)[1]
    if args.write:
        path.write_text(generated)
    else:
        require(generated==path.read_text(),'stale launch risk example')
