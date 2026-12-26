"""Measure how much of a second port's benefit one shared lane can recover."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.descriptor_lane import (PROGRAM, MATRIX, SLOW, Capture, JobDelays,
                                      audit_fences, fence_case, grants, install,
                                      milestone, require, simulate, workload)

MODES = ({},dict(reply_burst=1),dict(reply_burst=2),dict(dedicated=True))


def check_waits(job,limit):
    """Count grants lost by a continuously offered head within a setup window."""
    missed = [0,0]
    peak = [0,0]
    lock = None
    previous = -2
    for t,s,d,choice,ready in job['reply_mux']:
        if previous+1!=t:
            require(lock is None or job['events'][previous+1][0]=='X','withdrawn offer')
            missed = [0,0]
            lock = None
        previous = t
        offered = (s,d)
        selected = choice,offered[choice]
        require(selected[1]>=0 and (lock is None or lock==selected),'changed winner')
        lock = None if ready else selected
        for i,tag in enumerate(offered):
            if tag<0 or (ready and choice==i):
                missed[i] = 0
            elif ready:
                missed[i] += 1
                peak[i] = max(peak[i],missed[i])
                require(missed[i]<=(limit,1)[i],f'clock {t} unfair grant')
    require(lock is None or job['events'][previous+1][0]=='X','unfinished offer')
    return peak


def compare_ports(args,opts,delay,policy):
    runs = [simulate(args,dict(opts,**mode),Capture(1,0,delay),2,PROGRAM,policy)
            for mode in MODES]
    first = opts['reset'][0]
    for j in runs:
        require(j['c']==MATRIX,'bad product')
        require(j['events'][:first+1]==runs[0]['events'][:first+1],'different prefix')
        audit_fences(j)
    require(not any(grants(j) for j in runs[:3]),'two transfers on one lane')
    return runs


def replay(case=SLOW,policy='bounded'):
    edge,mask,old,write,read,delay = case
    args,opts = workload(edge,JobDelays(((1,old),(write,read))),mask)
    return compare_ports(args,opts,delay,policy)


def times(runs):
    return [j['publication_clocks'] for j in runs]


def capture_control(case,baseline):
    """Change only the logging resource on matched Burst 2 regressions."""
    edge,mask,old,write,read,delay = case
    args,opts = workload(edge,JobDelays(((1,old),(write,read))),mask)
    results = []
    for words,stage in ((1,0),(1,1),(2,0)):
        pair = [baseline[0],baseline[2]] if (words,stage)==(1,0) else [
            simulate(args,dict(opts,**MODES[i]),Capture(words,stage,delay),2,PROGRAM,'bounded')
            for i in (0,2)]
        for j in pair:
            require(j['c']==MATRIX and not grants(j),'invalid capture comparison')
            require(j['events'][:edge+1]==baseline[0]['events'][:edge+1],'changed prefix')
            audit_fences(j)
        check_waits(pair[1],2)
        results.append([[j['cycles'],j['publication_clocks']-j['cycles'],
                         j['publication_clocks'],len(j['coupled'])] for j in pair])
    return results


def sweep():
    totals = [Counter() for _ in MODES]
    controls = Counter()
    grid = product(range(38,46),('10000','100000','1000000','10000000','100000000'),
                   (1,),(1,4,9,18),(1,2),(12,64))
    for case in grid:
        ordered = replay(case,'split')
        bounded = replay(case)
        for i,(a,b) in enumerate(zip(times(ordered),times(bounded))):
            row = totals[i]
            row['ordered'] += a
            row['bounded'] += b
            row['win' if b<a else 'loss' if b>a else 'tie'] += 1
            base = bounded[0]['publication_clocks']
            row['faster' if b<base else 'slower' if b>base else 'even'] += 1
            if i in (1,2):
                for j in (ordered[i],bounded[i]):
                    for name,n in zip(('spill','descriptor'),check_waits(j,i)):
                        row[name] = max(row[name],n)
        if times(bounded)[2]>times(bounded)[0]:
            rows = capture_control(case,bounded)
            controls[(case[-1],*(b[i]-a[i] for a,b in rows for i in (2,3)))] += 1
    return totals,controls


def two_resets():
    rows = []
    for d in range(32,65):
        runs = compare_ports(*fence_case(d),12,'bounded')
        for i in (1,2):
            check_waits(runs[i],i)
        rows.append([d,*map(milestone,runs)])
    return rows


def panel(edge):
    jobs = replay((edge,*SLOW[1:]))
    return dict(edge=edge,times=times(jobs),install=list(map(install,jobs)),
                mux=[[r for r in j['reply_mux'] if r[0]>edge] for j in jobs[1:3]])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    options = parser.parse_args()
    stats,controls = sweep()
    # Capture delay followed by publication and joint deltas (Burst 2
    # minus spill first) for baseline, staging and two-word storage.
    require(controls==Counter({(64,9,0,-9,0,-9,-18):24,(64,2,-7,-9,-7,-9,-18):4}),
            'changed trace storage counterexamples')
    print(stats,controls,flush=True)
    case = (38,'100000000',1,1,1,64)
    capture = capture_control(case,replay(case))
    points = two_resets()
    print(Counter(tuple(r[-1] for r in p[1:]) for p in points),flush=True)
    data = dict(stats=stats,capture=capture,points=points,panels=[panel(44),panel(45)])
    path = ROOT/'examples'/'reply_burst-data.js'
    encoded = 'const replyBurst = '+json.dumps(data,separators=(',',':'))+';\n'
    if options.write:
        path.write_text(encoded)
    require(path.read_text()==encoded,'stale reply burst data')
