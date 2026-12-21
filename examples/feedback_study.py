"""Compile retry decisions offline and check the controller's actual choices."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from alignment import shift
from feedback import study
from blind_study import JOBS, OPTS, CAPACITY, CUT, COST
from retain_study import flags, inputs
from verify.retention import check


def command(opts,prefix,capacity,cut,cost,bits,actions):
    (slots,stage),(lines,space) = prefix
    local = opts[:2]+(slots,opts[3],stage)+opts[5:]
    table = ','.join(f'{l}:{s}:{w}' for l,s,w in actions)
    # Drop the absolute reset argument. The C++ port triggers on accepted bytes.
    args = flags(local,0)[:-2]+['--reset-after',str(cut),'--capacity',str(capacity),
                              '--update-split',f'{lines}:{space}','--switch-cost',str(cost),
                              '--read-bits',str(bits),'--retry-table',table]
    return local,args


def replay(binary,jobs,opts,capacity,cut,cost,policy,key):
    local,args = command(shift(opts,key),policy.prefix,capacity,cut,cost,policy.bits,policy.actions)
    run = json.loads(subprocess.check_output([binary,*args],input=inputs(jobs),text=True,timeout=15))
    plan = policy.profile[key]
    address = policy.addresses[key]
    wait = policy.actions[address][2]
    check(run,jobs,local,plan.reset,plan.splits,cost,wait,
          (policy.bits,policy.modulus,policy.actions,cut))
    if run['observation']['index']!=address or run['stats']['cycles']!=plan.cycles:
        raise ValueError('policy replay mismatch')
    return run


def experiment(binary):
    opts = OPTS[:8]+('00001',)
    args = JOBS,opts,CAPACITY,CUT,COST
    budgets = [(0,1),(0,30),(1,2),(2,2),(3,1),(3,2)]
    policies,lower = study(*args,budgets)
    delayed,_ = study(*args,[(3,2)],min_wait=1)
    joint = policies[3,2]
    rows = []
    for key in sorted(joint.profile):
        results = {}
        for label,policy in [('static',policies[0,1]),('dynamic',joint),('paid',delayed[3,2])]:
            run = replay(binary,*args,policy,key)
            results[label] = run['stats']['cycles']
        # Counterfactuals use the same prefix, layout and event trigger.
        # Only the decision for this address changes.
        index = joint.addresses[key]
        plan = joint.profile[key]
        choices = []
        for delay in (0,1):
            local,cli = command(shift(opts,key),joint.prefix,CAPACITY,CUT,COST,3,
                                [(2,3,delay)]*16)
            run = json.loads(subprocess.check_output([binary,*cli],input=inputs(JOBS),
                                                     text=True,timeout=15))
            check(run,JOBS,local,plan.reset,plan.splits,COST,delay,(3,2,[(2,3,delay)]*16,CUT))
            choices.append(run['stats']['cycles'])
        if choices[joint.actions[index][2]]!=results['dynamic']:
            raise ValueError('table differs from fixed action')
        rows.append(dict(offset=key,address=index,reset=plan.reset,choices=choices,**results))
    return dict(rows=rows,waits=[a[2] for a in joint.actions],lower=lower,
                bounds=[[b,m,p.worst,len(set(p.addresses.values()))] for (b,m),p in policies.items()],
                paid=delayed[3,2].worst)


def outputs(binary):
    yield 'feedback.js','const feedback = '+json.dumps(experiment(binary),separators=(',',':'))+';\n'


if __name__=='__main__':
    result = experiment(ROOT/'build/arrayscope')
    for b,m,t,n in result['bounds']:
        print(f'{b} read bits, reset mod {m}, {n} reachable rows, worst {t} clocks')
    print('Informed lower bound',result['lower'],'with mandatory delay after reoptimization',result['paid'])
    print('Wait bits in ascending address order',*result['waits'])
