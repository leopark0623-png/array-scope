"""Verify installed words and distinguish an interrupted pair of reversed lanes."""
import argparse
from itertools import combinations,permutations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify.diagnose import diagnose,require
from verify.handoff import make_plan
from verify.split_k import compare,expected,run
from verify.wiring import PROBES,ORDERED,SQUARES,NAMES,LINES,signatures,identify


def matrices(m,k,n,d):
    return ([[((i*7+j*3)%17)-8 for j in range(k)] for i in range(m)],
            [[((i*5+j*11)%19)-9 for j in range(n)] for i in range(k)])


def experiment(records,edges,tags=(2,1,4)):
    first,*rest = records
    args = (*matrices(*first),first[3],65536)
    opts = dict(posted=('guarded',2,(2,),'1'),reset=edges,
                replace=('overlap','1',[matrices(*q) for q in rest],[q[3] for q in rest]),
                descriptor=True,tags=tags)
    return args,opts


def control(args,opts):
    plan = make_plan(args,opts)
    job = run(*args,**opts,observe='data')
    compare(job,expected(*args,**opts))
    diagnose(job,2,'both',plan,require_data=True)
    return job,plan


def observe(records):
    rows = []
    clocks = 0
    for record in records:
        job,_ = control(*experiment([record],(),tags=(2,4,1)))
        clocks += job['cycles']
        states = job['descriptor_state']
        require(any(row[2]==2 for row in states),'expected high word first')
        rows.append(states[-1][8:])
    require(rows==list(map(list,records)),'changed installed fields')
    return rows,clocks


def scan_inputs(records):
    count = len(records)
    edges = tuple(7*i+6 for i in range(count))
    args,opts = experiment([*records,(1,1,1,1)],edges,tags=(2,4,1))
    return args,opts


def scan(records=PROBES):
    """Install each diagnostic shape and cancel before its first panel read."""
    count = len(records)
    job,_ = control(*scan_inputs(records))
    require(''.join(e[0] for e in job['events'])=='GGGGGIX'*count+'GGGGGIABTMCV',
            'changed scan timing')
    installed = [row for row in job['descriptor_state'] if job['events'][row[0]][0]=='I']
    require([r[7] for r in installed]==list(range(count+1)) and job['commit']==[count,7*count+11]
            and job['c']==[72],'missing sentinel or installation')
    return [r[8:] for r in installed[:-1]]


def faults():
    for dest in NAMES:
        for value in (0,1):
            yield 'stuck',dest,value
    for dest,src in permutations(NAMES,2):
        yield 'copy',dest,src
    for a,b in combinations(NAMES,2):
        yield 'swap',a,b


def inject(rows,case):
    """Edit the recorded fields, independently of the signature lookup."""
    kind,dest,src = case
    targets = [(dest,src)]
    if kind=='swap':
        targets.append((src,dest))
    result = []
    for row in rows:
        edited = list(row)
        for output,source in targets:
            i,b = LINES[NAMES.index(output)]
            if kind=='stuck':
                bit = source
            else:
                j,c = LINES[NAMES.index(source)]
                bit = (row[j]>>c)&1
            edited[i] = (edited[i]&~(1<<b)) | (bit<<b)
        result.append(edited)
    return result


def main(write):
    from wide_mutation import mutant
    def save(name,obj):
        path = ROOT/'examples'/('payload-'+name)
        text = json.dumps(obj,separators=(',',':'))
        if name.endswith('.js'):
            text = 'const payloadData = '+text+';'
        if write:
            path.write_text(text+'\n')
        require(path.read_text()==text+'\n','stale '+name)

    flat = (2,2,2,2)
    args,opts = experiment([flat,(3,5,2,1),flat],(7,10))
    good,plan = control(args,opts)
    with mutant('lanes') as binary:
        bad = run(*args,**opts,binary=binary,observe='data')
    before,after = [],[]
    for job,rows in ((good,before),(bad,after)):
        legacy = job.copy()
        rows.extend(legacy.pop('descriptor_state'))
        diagnose(legacy,2,'both',plan,require_shadow=True)
        require(legacy=={k:v for k,v in good.items() if k!='descriptor_state'},'changed control')
    require([a[0] for a,b in zip(before,after,strict=True) if a!=b]==[9],'changed lane failure')
    try:
        diagnose(bad,2,'both',plan,require_data=True)
    except ValueError as exc:
        require(str(exc)=='clock 9 job 1 pending.M expected 3 got 5',str(exc))
        print(exc)
    else:
        raise ValueError('missed reversed lanes')
    save('plan.json',plan)
    save('control.json',good)
    save('reversed.json',bad)
    print('same publication',good['commit'],good['c'])
    probes,p = observe(PROBES)
    require(scan()==probes,'scan and full products disagree')
    baseline,b = observe(SQUARES)
    ordered,o = observe(ORDERED)
    print('square, sorted, signature clocks',b,o,p)
    require(len(set(signatures(probes))|{0,63})==33,'ambiguous signatures')
    stats = {k:[0,0,0] for k in ('stuck','copy','swap')}
    for case in faults():
        row = stats[case[0]]
        row[0] += inject(baseline,case)!=baseline
        require(identify(inject(probes,case))==case,'incorrect diagnosis '+str(case))
        row[1] += inject(ordered,case)!=ordered
        row[2] += 1
    print('square and sorted detections, signature diagnoses',stats)
    require(stats==dict(stuck=[51,62,62],copy=[760,896,930],swap=[380,448,465]),
            'changed fault coverage')
    save('installed.json',probes)
    save('swap.json',inject(probes,('swap','M4','D7')))
    save('data.js',dict(probes=probes,squares=baseline,ordered=ordered,lines=NAMES,stats=stats,clocks=[b,o,p]))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write',action='store_true')
    group.add_argument('--scan',action='store_true',help='print six installed fields records as JSON')
    args = parser.parse_args()
    if args.scan:
        print(json.dumps(scan(),separators=(',',':')))
    else:
        main(args.write)
