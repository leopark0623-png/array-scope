"""Independent timing reconstruction and offline data for the job 51 channel."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
import sys

if __name__ == '__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from examples.calendar_switch import timeline
from examples.late_feedback import ROOT, source, stationary, table
from examples.sample_time import calendar

BINARY = ROOT/'build/late-feedback'
DEMO = [(36,34,37),(1854,35,56),(36,52,61)]


def traces(c,records):
    stream = ''.join(' '.join(map(str,row))+'\n' for row in records)
    lines = subprocess.check_output([BINARY,'--read-trace'],text=True,
                                    input=source(c)+stream).splitlines()
    if len(lines)!=65*len(records):
        raise ValueError('trace length')
    for i in range(0,len(lines),65):
        head = lines[i].split()
        if len(head)!=8 or head[0]!='read':
            raise ValueError('read summary')
        jobs = []
        for j,line in enumerate(lines[i+1:i+65],1):
            fields = line.split()
            if fields[:2]!=['job',str(j)] or len(fields)!=6:
                raise ValueError('job order')
            jobs.append(tuple(map(int,fields[2:])))
        yield tuple(map(int,head[1:])),jobs


def cohort(c):
    """Noiseless membership by elapsed times. Share prefixes after job 39."""
    moving = [r[1] for r in c[0]]
    fixed = [r[1] for r in c[1]]
    period = len(moving)
    for p,row in enumerate(c[0]):
        first = p+row[3]
        first += moving[first%period]
        # Up to a, all jobs use the moving calendar. Try every end of
        # the stationary interval, reusing the portion through b.
        for a in range(2,63):
            if a<=39:
                if a>2:
                    step = moving[first%period]
                    first += step+(2 if a==20 else 0)
                    if a==3:
                        start = first
                    if a==33:
                        duration = step
                    if a==35:
                        stop = first
            now = first
            for b in range(a+1,64):
                if b<=39:
                    t = fixed[now%period]
                    now += t+(2 if b==20 else 0)
                    if b==3:
                        start = now
                    if b==33:
                        duration = t
                    if b==35:
                        stop = now
                if b<=39 or b==a+1:
                    tail = now
                    for j in range(b+1,40):
                        t = moving[tail%period]
                        tail += t+(2 if j==20 else 0)
                        if j==33:
                            duration = t
                        if j==35:
                            stop = tail
                    hit = (912<=duration<=943 and 36016<=tail-p<=36127
                           and 29564<=stop-start<=29572)
                if hit:
                    yield p,a,b


def outcome(c,p,a,b,stall):
    """Return the deadline and both last-pause outcomes under a launch stall."""
    rows = calendar(c,0,a,b)
    prefix = timeline(rows,p,True,(20,47,55))
    end = prefix[50][2]+1
    read = end-(prefix[38][2]+1)
    def finish(last):
        now = end+stall
        for j in range(52,65):
            now += rows[j-1][now%len(rows[j-1])][1]
            if j==55:
                deadline = now-end
            if j==last:
                now += 2
        return deadline,now-p
    deadline,keep = finish(55)
    _,move = finish(59)
    choices = []
    if read-4<=10861:
        choices.append(move)
    if read+4>10861:
        choices.append(keep)
    return deadline,keep,max(choices)


def independent(c):
    deadlines = Counter()
    changes = defaultdict(list)
    stalls = [[] for _ in range(9)]
    for case in cohort(c):
        age,keep,choice = outcome(c,*case,0)
        deadlines[age] += 1
        if choice!=keep:
            changes[age].append(keep-choice)
        stalls[0].append(choice-keep)
        for delay in range(1,9):
            stalls[delay].append(outcome(c,*case,delay)[2]-keep)
    return dict(deadlines=[sum(deadlines.values()),min(deadlines),max(deadlines)],
                steps=[[k,len(v),sum(v)] for k,v in sorted(changes.items())],
                stalls=[[i,sum(x<0 for x in v),v.count(0),sum(x>0 for x in v),sum(v),max(v)]
                        for i,v in enumerate(stalls)])


def dataset(c):
    lines = subprocess.check_output([BINARY,'--read-cost'],text=True,input=source(c)).splitlines()
    summary = {'steps':[],'stalls':[]}
    for line in lines:
        name,*fields = line.split()
        values = list(map(int,fields))
        if name=='deadlines':
            summary[name]=values
        elif name in ('step','stall'):
            summary[name+'s'].append(values)
        else:
            raise ValueError(name)
    records = [(*case,block,delay,0,0,0,0,0,0,0) for case in DEMO
               for block,delay in [(0,0),(0,65535),*((1,i) for i in range(1,9))]]
    runs = []
    for state,jobs in traces(c,records):
        runs.append([state[0],state[3],state[5],state[6],*[j[0]+j[1]-jobs[0][0] for j in jobs[50:]]])
    summary['examples'] = [[*case,runs[i*10:(i+1)*10]] for i,case in enumerate(DEMO)]
    return summary


if __name__ == '__main__':
    c = table(),stationary()
    if sys.argv[1:]==['--json']:
        print(json.dumps(dataset(c),separators=(',',':')))
    elif not sys.argv[1:]:
        print(json.dumps(independent(c)))
    else:
        sys.exit('usage: read_cost.py [--json]')
