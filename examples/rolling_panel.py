"""Replay the complete matched-read panel with one fixed lifetime."""
from collections import Counter
from dataclasses import replace
from itertools import islice
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.parity_panel import batch_run, cases, inspect
from examples.replay_size import FLAGS, WATCH
from verify.edges import require
from verify.watch import check


def records(lines):
    events = []
    for line in lines.splitlines():
        events.append(line)
        if line=='unproven' or line.startswith('end '):
            yield events
            events = []
    require(not events,'partial capture')


def times(events):
    """First two original acceptances, copy offers and copy acceptances."""
    original, offered, discarded = [], [], []
    t = 0
    for line in events:
        if line.startswith(('tick ','reset ','tail ')):
            t += 1
        elif line.startswith(('take ','drop ')) and len(original)<2:
            original.append(t)
        elif line.startswith(('discard ','hold-copy ')):
            if len(offered)==len(discarded):
                offered.append(t)
            if line.startswith('discard '):
                discarded.append(t)
    require(len(original)==2,'missing source')
    return original,offered,discarded


def audit_deadlines(c,events):
    original,offers,ends = times(events)
    require(len(offers)==len(ends)==2,'expected two completed copies')
    # Rolling service preserves acceptance order, including cancelled reads.
    ages = [s-a for a,s in zip(original,offers,strict=True)]
    require(c.echo_delay<=ages[0]<=c.lifetime and
            c.second_delay<=ages[1]<=c.lifetime,'first offer outside window')
    return original,ends,ages


def run(batch,n,packed,counts):
    flag = FLAGS[packed]
    old = subprocess.check_output([WATCH,flag,'--slow-read',str(n)],text=True,
                                  input=''.join(c.line() for c in batch),timeout=60)
    jobs = [replace(c,sharing='rolling') for c in batch]
    result = batch_run(WATCH,jobs,flag,'--slow-read',str(n))
    clocks = inspect(jobs,result,packed,counts,slow_read=n)
    rows = []
    for c,j,before,after,end in zip(batch,jobs,records(old),records(result[0]),clocks,strict=True):
        check(c,before,packed=packed,slow_read=n)
        x,_,_ = times(before)
        gap = x[1]-x[0]
        previous = None if before[-1]=='unproven' else int(before[-1].split()[1])
        require((previous is None)==(gap+3>20),'unexpected baseline decision')
        require(end is not None,'rolling refusal')
        y,done,ages = audit_deadlines(j,after)
        require(y[0]==x[0] and y[1]>=x[1],'changed first acceptance or earlier second')
        counts['early'] += int(done[0]<y[1])
        counts['delayed'] += int(y[1]>x[1])
        counts['max_delay'] = max(counts['max_delay'],y[1]-x[1])
        counts['max_age'] = max(counts['max_age'],*ages)
        rows.append((gap,previous,end))
    return rows


def panel(n,mask):
    counts = Counter()
    it = (replace(c,first=0,second=1,mask=mask) for c in cases())
    while batch := list(islice(it,32)):
        left,right = [run(batch,n,p,counts) for p in (False,True)]
        for a,b in zip(left,right,strict=True):
            counts['pairs'] += 1
            if a[1] is None or b[1] is None:
                counts['over_cap' if max(a[0],b[0])+3>64 else 'within_cap'] += 1
                continue
            counts['common_pairs'] += 1
            for _,old,new in (a,b):
                counts['old_clocks'] += old
                counts['new_clocks'] += new
                counts['slower' if new>old else 'faster' if new<old else 'equal'] += 1
    require(counts['pairs']==5580,'incomplete grid')
    return dict(counts)
