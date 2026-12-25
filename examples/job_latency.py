"""Compare issue-indexed delays with matched delays for each job and operation."""
from argparse import ArgumentParser
import csv
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.spill_banks import POLICIES, audit, case, checked_bounds
from verify.posted import JobDelays

MODES = ('order','anchor','first','both')
CSV = ROOT / 'examples/job-latency.csv'


def fixture(policy, mode, delay, second, ack, baseline=None):
    if mode not in MODES or second is None or ack not in ('1','0001'):
        raise ValueError('expected a delay mode, two resets and a supported mask')
    args, opts = case(policy,delay,second,ack=ack)
    if mode != 'order':
        if mode=='anchor':
            if baseline is None:
                baseline,_ = replay('address','order',delay,second,ack)
            # The fourth accepted request is the only other slow request
            # in this five-operation workload. Unissued requests default to 1.
            slow = set(list(baseline)[::3])
            table = JobDelays(tuple(tuple(delay if (g,op) in slow else 1 for op in 'WR')
                                    for g in range(3)))
        else:
            table = JobDelays(((delay,1),(delay if mode=='both' else 1,1),(1,1)))
        opts['posted'] = (policy,2,table,ack)
    return args,opts


def check_service(job, starts, mode, delay, ack, baseline=None):
    """Reconstruct every spill response from first principles on a dedicated lane."""
    live = {}
    actual = {t:tag for t,tag,*_ in job['returns']}
    tag = 0
    for t,event in enumerate(job['events']):
        winner = None
        if event[0]!='X' and ack[t%len(ack)]=='1' and live:
            due,key = min((due,key) for key,due in live.items())
            if due <= t:
                winner = key
                del live[key]
        if actual.get(t)!=winner:
            raise ValueError(f'clock {t} unexpected spill service')
        if tag<len(starts) and starts[tag][0]==t:
            _,owner,op,_ = starts[tag]
            slow = tag%3==0 if mode=='order' else (
                op=='W' and (owner==0 or (mode=='both' and owner==1)))
            if mode=='anchor':
                same = baseline.get((owner,op))
                slow = same is not None and sum(t<same[0] for t,_ in baseline.values())%3==0
            live[tag] = t+(delay if slow else 1)
            tag += 1
    if live or tag!=len(starts) or len(actual)!=len(starts):
        raise ValueError('missing spill transaction')


def replay(policy, mode, delay=64, second=17, ack='1', baseline=None):
    if mode=='anchor' and baseline is None:
        baseline,_ = replay('address','order',delay,second,ack)
    args,opts = fixture(policy,mode,delay,second,ack,baseline)
    job,_ = checked_bounds(args,opts)
    starts = audit(job,opts)
    check_service(job,starts,mode,delay,ack,baseline)
    end = {tag:t for t,tag,*_ in job['returns']}
    rows = {(g,op):(t,end[i]) for i,(t,g,op,_) in enumerate(starts)}
    return rows,job['commit'][1]


def sweep():
    for ack in ('1','0001'):
        originals = {}
        for mode in MODES:
            saved = []
            extra = 0
            for delay in range(1,65):
                for x in range(9,25):
                    base = originals.get((delay,x))
                    (a,ta),(b,tb) = [replay(p,mode,delay,x,ack,base[0] if base else None)
                                     for p in POLICIES]
                    if mode=='order':
                        originals[delay,x] = (a,ta)
                    if mode=='anchor' and (a,ta)!=base:
                        raise ValueError('one-bank replay changed under anchored service')
                    saved.append(ta-tb)
                    extra += len(b)>len(a)
            yield dict(mask=ack,mode=mode,faster=sum(d>0 for d in saved),
                       equal=saved.count(0),slower=sum(d<0 for d in saved),
                       min_saved=min(saved),max_saved=max(saved),more_traffic_cases=extra)


def report(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out,fieldnames=tuple(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def demo():
    def sample(policy,mode,d,ack):
        rows,t = replay(policy,mode,d,17,ack)
        return [t,*rows[2,'R'],rows.get((1,'W'),(None,None))[1]]
    cases = {ack:[[[sample(p,m,d,ack) for p in POLICIES] for m in MODES]
                  for d in range(1,65)] for ack in ('1','0001')}
    return 'const latencyRuns = '+json.dumps(cases,separators=(',',':'))+';\n'


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--write',action='store_true')
    p.add_argument('--demo',action='store_true')
    p.add_argument('--delay',type=int,choices=range(1,65))
    p.add_argument('--second',type=int,choices=range(9,25))
    p.add_argument('--mask',choices=('1','0001'))
    args = p.parse_args()
    if args.write or args.check:
        if args.delay or args.second or args.mask:
            p.error('sweep does not accept case options')
        target = CSV.with_name('job-latency.js') if args.demo else CSV
        data = demo() if args.demo else report(list(sweep()))
        if not args.demo:
            print(data,end='')
        if args.write:
            target.write_text(data,encoding='utf-8')
        elif target.read_text(encoding='utf-8')!=data:
            raise ValueError('changed latency comparison')
    elif args.demo:
        p.error('use --demo with --write or --check')
    else:
        for mode in MODES:
            for policy in POLICIES:
                rows,t = replay(policy,mode,args.delay or 64,args.second or 17,args.mask or '1')
                print(mode,policy,'publish',t,rows)
