"""Regenerate the offline decision frontier and replay a selected branch."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.calendar_switch import PERIOD, batch, stationary, table, timeline

PAGE = ROOT/'pause-revision.html'
BIN = 16
PHASE = 2016


def compile_plans(calendars, queries, pair=False, phase=PHASE, initial=1, delayed=1, *, adjacent=False):
    raw = f'{phase} {initial} {delayed} {int(pair)}\n'
    raw += ''.join(f'{r[1]} {r[3]}\n' for rows in calendars for r in rows)
    raw += ''.join('%d %d %d %d\n'%q for q in queries)
    cmd = [ROOT/'build/pause-revision']
    if adjacent:
        cmd.append('--adjacent')
    lines = subprocess.check_output(cmd,input=raw,text=True).splitlines()
    ideal = list(map(int,lines[0].split()))
    if len(ideal) != (2 if pair else 63)*(3 if adjacent else 1):
        raise ValueError('incorrect number of cuts')
    policies = []
    for (m,k,width,wait),line in zip(queries,lines[1:],strict=True):
        f,r,*data = map(int,line.split())
        if len(data)<10 or (len(data)-6)%4:
            raise ValueError('malformed policy')
        branches = {str(data[i]):data[i+1:i+4] for i in range(6,len(data),4)}
        policies.append(dict(sample=m,locked=k,width=width,wait=wait,frozen=f,peak=r,
                             common=data[:3],fallback=data[3:6],branches=branches))
    return ideal,policies


def replay(calendars,policy,cut,error,direct=False,*,phase=PHASE):
    rows = batch(calendars,1,cut)
    sample = policy['sample']
    base = timeline(rows,phase,True,policy['fallback'])
    report = base[sample-1][1]+error
    key = str(report//policy['width'])
    plan = policy['branches'].get(key,policy['fallback'])
    trace = timeline(rows,phase,True,plan,calendars if direct else None)
    if trace[:policy['locked']+1] != base[:policy['locked']+1]:
        raise AssertionError('committed jobs changed')
    return trace[-1][2]+1-phase, plan, report


def frontier(calendars):
    trials = [(j,j,BIN,0) for j in range(3,64)]
    waits = [(j,j,BIN,1) for j in range(3,61)]
    delays = [(15,j,BIN,0) for j in range(15,64)]
    ideal,policies = compile_plans(calendars,trials+waits+delays)
    return dict(ideal=ideal,revise=policies[:61],wait=policies[61:119],delay=policies[119:],
                phase=PHASE,first=calendars[1][PHASE][3],
                warm=[[r[1] for r in c] for c in calendars])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emit',action='store_true')
    parser.add_argument('--audit',action='store_true')
    parser.add_argument('--cut',type=int,choices=range(2,65),default=2,metavar='2..64')
    parser.add_argument('--error',type=int,choices=range(-2,3),default=0)
    parser.add_argument('--sample',type=int,choices=range(3,64),default=15,metavar='3..63')
    args = parser.parse_args()
    c = table(),stationary()
    if args.emit or args.audit:
        data = frontier(c)
        if args.emit:
            print(json.dumps(data,separators=(',',':')))
            return
        body = PAGE.read_text().split('<script type="application/json" id="data">')[1].split('</script>')[0]
        if json.loads(body) != data:
            raise SystemExit('stale page data')
        for key in ('revise','wait','delay'):
            trials = data[key]
            best = min(trials,key=lambda p:p['peak'])
            print(key,len(trials),'settings, best peak',best['peak'],'at job',best['sample'])
        return
    ideal,(policy,) = compile_plans(c,[(args.sample,args.sample,BIN,0)])
    elapsed,plan,report = replay(c,policy,args.cut,args.error,direct=True)
    print('reported',report,'pauses',plan,'elapsed',elapsed,'excess',elapsed-ideal[args.cut-2])


if __name__ == '__main__':
    main()
