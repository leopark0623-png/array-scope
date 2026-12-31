"""Replay the job-51 decision and check the limits of a fixed continuation."""
from pathlib import Path
import subprocess
import sys

if __name__ == '__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from examples.calendar_switch import timeline
from examples.late_feedback import ROOT, source, stationary, table
from examples.sample_time import calendar
from examples.timestamp_margin import BASE, PLANS, cases

COLLISION = [(43,36,42),(75,37,44),(115,39,41),(115,41,47),(115,42,46),
             (115,42,51),(115,42,52),(1891,42,53),(115,43,47),(115,53,63),(115,57,63)]
PAIR = [(1854,35,56),(1854,49,50)]


def certificate(c,optimum):
    losses = []
    for t,costs in cases(c,optimum,COLLISION):
        if (t[32]-t[31],t[38],t[34]-t[2]) != (924,36037,29568):
            raise ValueError('witnesses no longer share the same reports')
        losses.append(costs)
    peaks = [max(column) for column in zip(*losses,strict=True)]
    cap = min(peaks)
    penalty = {plan:max(row[j]-row[BASE] for row in losses)
               for j,plan in enumerate(PLANS) if peaks[j]==cap}
    return cap,penalty


def replay(c,records,mode='--wide'):
    payload = ''.join(' '.join(map(str,record))+'\n' for record in records)
    output = subprocess.check_output([ROOT/'build/late-feedback',mode],
                                     text=True,input=source(c)+payload)
    return [tuple(map(int,line.split())) for line in output.splitlines()]


def observe(c,p,a,b,verify=False):
    rows = calendar(c,0,a,b)
    # The last pause lies after the observation. It cannot influence this read.
    t = timeline(rows,p,True,(20,47,55),c if verify else None)
    return (t[32][1],t[38][2]+1-p,t[2][2]+1-p,t[34][2]+1-p,t[50][2]-t[38][2])


def demo(c,optimum):
    records = []
    for p,a,b in PAIR:
        d,e,start,stop,late = observe(c,p,a,b)
        records.extend([(d,e,start,stop,51,v) for v in (-1,late)])
    plans = replay(c,records)
    for i,(p,a,b) in enumerate(PAIR):
        rows = calendar(c,0,a,b)
        best = optimum(rows,p)
        for j in (2*i,2*i+1):
            finish = timeline(rows,p,True,plans[j])[-1][2]+1-p
            yield (p,a,b,records[j][-1],plans[j][-1],finish-best)


if __name__ == '__main__':
    sys.path.insert(0,str(ROOT/'tests'))
    from test_pause_frontier import optimum
    calendars = table(),stationary()
    print('Fixed peak and penalties on eleven witnesses',certificate(calendars,optimum))
    print('phase a b late_read last_pause excess')
    for row in demo(calendars,optimum):
        print(*row)
