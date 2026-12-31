"""Rebuild the tradeoff curves and replay any supported launch and reading."""
import argparse
from pathlib import Path
import subprocess
import sys
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.launch_window import (CUTS, PERIOD, TRAIN, embedded, launches, lower_bounds,
                                    replay, stationary, table)
from examples.calendar_switch import batch, timeline

PAGE = ROOT/'pause-frontier.html'
WIDTHS = (1,8,16,65535)


def compile_curves(calendars,sample,widths=WIDTHS):
    source = ''.join(f'{x[1]} {y[1]} {y[3]}\n' for x,y in zip(*calendars,strict=True))
    source += ' '.join(map(str,(sample,*widths)))+'\n'
    lines = subprocess.check_output([ROOT/'build/pause-frontier'],text=True,input=source)
    curves = {str(w):[] for w in widths}
    for line in lines.splitlines():
        m,w,window,full,absent_window,absent_full,*rest = map(int,line.split())
        if m!=sample or len(rest)<7 or (len(rest)-3)%4:
            raise ValueError('malformed compiler output')
        branches = {str(rest[i]):rest[i+1:i+4] for i in range(3,len(rest),4)}
        curves[str(w)].append(dict(sample=m,locked=m,width=w,window=window,full=full,
                                   absent=[absent_window,absent_full],fallback=rest[:3],
                                   branches=branches))
    if not all(curves.values()):
        raise ValueError('incomplete frontier')
    return curves


def generate(c):
    return dict(curves={str(m):compile_curves(c,m) for m in (18,23)},
                starts=launches(c[1]),warm=[[r[1] for r in calendar] for calendar in c])


def schedule(data,m,width,limit):
    choices = [p for p in data['curves'][str(m)][str(width)] if p['window']<=limit]
    if not choices:
        raise ValueError('no feasible policy at this window limit')
    return choices[-1]


def evaluate(data,policies):
    """Check maxima by replaying actual gaps from job 3, without suffix merging."""
    states = {(p+t)%PERIOD for p,t in enumerate(data['starts'])}
    local = {(p+data['starts'][p])%PERIOD for p in TRAIN}
    peaks = [[0,0] for _ in policies]
    warm = data['warm']
    for c in CUTS:
        optimum = lower_bounds(warm,c)
        for q in states:
            for peak,p in zip(peaks,policies):
                for error in range(-2,3):
                    now = q
                    plan = p['fallback']
                    for j in range(3,65):
                        t = warm[int(j<=c)][now%PERIOD]
                        now += t+2*(j in plan)
                        if j==p['sample']:
                            plan = p['branches'][str((t+error)//p['width'])]
                    loss = now-q-optimum[q]
                    if q in local:
                        peak[0] = max(peak[0],loss)
                    peak[1] = max(peak[1],loss)
    return peaks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--emit',action='store_true')
    mode.add_argument('--audit',action='store_true')
    parser.add_argument('--sample',type=int,choices=(18,23),default=18)
    parser.add_argument('--width',type=int,choices=WIDTHS,default=16)
    parser.add_argument('--limit',type=int,default=588)
    parser.add_argument('--phase',type=int,choices=range(PERIOD),default=300,metavar='0..2111')
    parser.add_argument('--cut',type=int,choices=CUTS,default=2,metavar='2..64')
    parser.add_argument('--error',type=int,choices=range(-2,3),default=-2)
    parser.add_argument('--missing',action='store_true')
    args = parser.parse_args()
    c = table(),stationary()
    if args.emit or args.audit:
        data = generate(c)
        if args.emit:
            print(json.dumps(data,separators=(',',':')))
        else:
            if data!=embedded(PAGE):
                raise SystemExit('stale frontier data')
            policies = data['curves']['18']['16']
            measured = evaluate(data,policies)
            if measured!=[[p['window'],p['full']] for p in policies]:
                raise SystemExit('independent peak mismatch')
            print('Job 18, width 16, verified (window, full)',measured)
        return
    data = embedded(PAGE)
    try:
        policy = schedule(data,args.sample,args.width,args.limit)
    except ValueError as exc:
        parser.error(str(exc))
    p = args.phase
    start = data['starts'][p]
    optimum = start+lower_bounds(data['warm'],args.cut)[(p+start)%PERIOD]
    if args.missing:
        plan = policy['fallback']
        trace = timeline(batch(c,1,args.cut),p,True,plan,c)
        elapsed,report = trace[-1][2]+1-p,'missing'
    else:
        elapsed,plan,report = replay(c,policy,args.cut,args.error,True,phase=p)
    print('report',report,'gaps',plan,'elapsed',elapsed,'optimum',optimum,'excess',elapsed-optimum)


if __name__=='__main__':
    main()
