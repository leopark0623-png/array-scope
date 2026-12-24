"""Hold arming and copy order fixed, then vary the grant rule."""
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
from examples.rolling_panel import records, audit_deadlines, times
from verify.edges import require
from verify.watch import check


def batch_panel(batch,n,packed,stats,extremes):
    args = [FLAGS[packed],'--slow-read',str(n)]

    def events(mode):
        jobs = ''.join(replace(c,sharing=mode).line() for c in batch)
        return records(subprocess.check_output([WATCH,*args],input=jobs,text=True,timeout=60))

    jobs = [replace(c,sharing='lend') for c in batch]
    result = batch_run(WATCH,jobs,*args)
    ends = inspect(jobs,result,packed,stats,slow_read=n)
    for c,control,before,after,end in zip(jobs,events('greedy'),events('rolling'),
                                         records(result[0]),ends,strict=True):
        # Greedy is only a timestamp reference for B, even on a refusal.
        base = times(control)[0]
        old = replace(c,sharing='rolling')
        check(old,before,packed=packed,slow_read=n)
        x,_,_ = audit_deadlines(old,before)
        y,done,ages = audit_deadlines(c,after)
        require(x[0]==base[0]==y[0] and min(x[1],y[1])>=base[1],'unexpected original')
        require(end is not None and before[-1].split()[2:]==after[-1].split()[2:],
                'publication mismatch')
        stats['runs'] += 1
        stats['late_before'] += int(x[1]>base[1])
        stats['late_after'] += int(y[1]>base[1])
        stats['recovered'] += int(x[1]>base[1]==y[1])
        stats['max_age'] = max(stats['max_age'],*ages)
        stats['post_result'] += int(done[1]>=end)
        previous = int(before[-1].split()[1])
        delta = end-previous
        kind = 'slower' if delta>0 else 'faster' if delta<0 else 'equal'
        stats[kind] += 1
        if x[1]>base[1]:
            stats['late_'+kind] += 1
        for name,rows,clock in [('rolling',before,previous),('lend',after,end)]:
            stats[name+'_clocks'] += clock
            stats[name+'_queue'] += rows.count('wait queue')
            stats[name+'_credit'] += rows.count('wait credit')
            stats[name+'_holds'] += sum(s.startswith(('hold ','old ')) for s in rows)
            stats[name+'_observed'] += sum(s.startswith(('tick ','reset ','tail ')) for s in rows)
        for key,value in [('slowdown',delta),('gain',-delta),
                          ('queue_increase',after.count('wait queue')-before.count('wait queue'))]:
            if value>extremes.get(key,{}).get('value',0):
                extremes[key] = dict(value=value,stimulus=c.line().strip(),args=args,
                                     rolling=previous,lend=end)


def panel(n,mask):
    stats,extremes = Counter(),{}
    it = (replace(c,first=0,second=1,mask=mask) for c in cases())
    while batch := list(islice(it,32)):
        for packed in (False,True):
            batch_panel(batch,n,packed,stats,extremes)
    require(stats['runs']==11160,'incomplete panel')
    return dict(stats=dict(stats),extremes=extremes)
