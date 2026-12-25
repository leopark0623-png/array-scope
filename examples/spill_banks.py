"""Measure recovery when consecutive jobs use separate spill address ranges."""
from argparse import ArgumentParser
from collections import Counter
import csv
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.reshape import checked_bounds
from verify.recovery_history import history
from verify.posted import spill_delay
from verify.split_k import run

BASE = ([[2,3]], [[5],[7]])
MIDDLE = ([[11,2]], [[7],[9]])
FINAL = ([[-128,127]], [[127],[127]])
POLICIES = ('address','alternate')
DATA = ROOT / 'examples/bank-data.js'


def case(policy, delay, second=None, constant=False, ack='1'):
    if policy not in POLICIES or type(delay) is not int or not 1 <= delay <= 64:
        raise ValueError('expected address or alternate and delay 1..64')
    if second is not None and (type(second) is not int or not 9 <= second <= 24):
        raise ValueError('expected second reset at 9..24')
    edges = (8,) if second is None else (8,second)
    rest = [FINAL] if second is None else [MIDDLE,FINAL]
    delays = (delay,) if constant else (delay,1,1)
    return (*BASE,1,18,('1','1','1')), dict(
        descriptor=True, reset=edges, posted=(policy,2,delays,ack),
        replace=('overlap','1',rest,[1]*len(rest)))


def audit(job, opts):
    """Check accepted physical addresses and values directly from operands."""
    jobs = [BASE,*opts['replace'][2]]
    policy, slots, delays, ack = opts['posted']
    starts = []
    owner = 0
    seen = set()
    for t,e in enumerate(job['events']):
        op = e[0]
        if op == 'X':
            owner += 1
        if op not in ('H','W','R','J'):
            continue
        address = 256 if policy=='alternate' and owner%2 else 0
        if e[2:4] != [address,4]:
            raise ValueError(f'clock {t} wrong spill bank or width')
        if op in ('W','R') and e[4]:
            if (owner,op) in seen or (op=='R' and (owner,'W') not in seen):
                raise ValueError(f'clock {t} invalid issue sequence')
            starts.append((t,owner,op,address))
            seen.add((owner,op))
    if owner != len(jobs)-1 or (owner,'R') not in seen:
        raise ValueError('incomplete replacement')
    for t,tag,op,address,old,x,y in job['returns']:
        start,g,kind,pos = starts[tag]
        a,b = jobs[g]
        if (op,address,x,y) != (kind,pos,a[0][0]*b[0][0],0):
            raise ValueError(f'clock {t} wrong first product for job {g}')
        if t < start+spill_delay(delays,tag,g,kind) or ack[t%len(ack)]!='1':
            raise ValueError(f'clock {t} return outside service')
    history(job)
    if job['c']!=[-127] or job['commit']!=[owner,job['cycles']-1]:
        raise ValueError('wrong final job or sum')
    return starts


def measure(policy, delay, second=None, constant=False, ack='1'):
    args, opts = case(policy, delay, second, constant, ack)
    job, recovery = checked_bounds(args,opts)
    starts = audit(job,opts)
    receipts = {r[1]:r for r in job['returns']}
    transfers = [[t,receipts[i][0],g,op,pos,receipts[i][5]]
                 for i,(t,g,op,pos) in enumerate(starts)]
    return dict(recovery=recovery.observed, commit=job['commit'][1], transfers=transfers,
                stalls=sum(e[0]=='H' for e in job['events']))


def sweep(ack='1'):
    for constant in (False,True):
        for double in (False,True):
            counts = Counter()
            savings = []
            for delay in range(1,65):
                for x in (range(9,25) if double else [None]):
                    a,b = [measure(p,delay,x,constant,ack) for p in POLICIES]
                    delta = a['recovery']-b['recovery']
                    counts['win' if delta>0 else 'loss' if delta<0 else 'tie'] += 1
                    savings.append(delta)
            yield dict(ack=ack,constant=constant,double=double,win=counts['win'],
                       tie=counts['tie'],loss=counts['loss'],low=min(savings),high=max(savings))


def mutation():
    """Remove the stale store fence in an isolated build. Two resets wrap the bank."""
    with TemporaryDirectory() as tmp:
        src = Path(tmp)/'src'
        shutil.copytree(ROOT/'src',src)
        header = src/'posted.hpp'
        code = header.read_text()
        site = 'if (e.pos==pos) return 2;'
        if code.count(site)!=1:
            raise ValueError('review stale store mutation')
        header.write_text(code.replace(site,'if (e.pos==pos && !e.stale) return 2;'))
        exe = Path(tmp)/'unsafe'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22',src/'split_k.cpp','-o',exe],check=True)
        args,opts = case('alternate',12,9)
        bad = run(*args,**opts,binary=exe)
        good,_ = checked_bounds(args,opts)
        if good['c']!=[-127] or bad['c']!=[16139] or bad['returns'][-1][5]!=10:
            raise ValueError(('changed wrap example',bad['returns'],bad['c']))
        for check, reason in [(history,'still owned'),(lambda j:audit(j,opts),'wrong first product')]:
            try:
                check(bad)
            except ValueError as err:
                if reason not in str(err):
                    raise
                print('Rejected:',err)
            else:
                raise ValueError('missed stale write')
        print('Two resets, unsafe sum 16139, protected sum -127')


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    action = p.add_mutually_exclusive_group()
    action.add_argument('--check',action='store_true')
    action.add_argument('--write',action='store_true')
    action.add_argument('--mutate',action='store_true')
    action.add_argument('--sweep',action='store_true')
    action.add_argument('--delay',type=int,choices=range(1,65))
    p.add_argument('--second',type=int,choices=range(9,25))
    p.add_argument('--constant',action='store_true')
    args = p.parse_args()
    if (args.second is not None or args.constant) and args.delay is None:
        p.error('use --delay with --second or --constant')
    if args.mutate:
        mutation()
    elif args.sweep:
        rows = [row for mask in ('1','0001') for row in sweep(mask)]
        stream = io.StringIO()
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        print(stream.getvalue(),end='')
        if DATA.with_name('bank-sweep.csv').read_text(encoding='utf-8') != stream.getvalue():
            raise ValueError('review changed recovery counts')
    elif args.write or args.check:
        data = [[[measure(policy,d,x) for policy in POLICIES] for d in range(1,65)]
                for x in (None,9,17)]
        content = 'const bankRuns = '+json.dumps(data,separators=(',',':'))+';\n'
        if args.write:
            DATA.write_text(content,encoding='utf-8')
        elif DATA.read_text(encoding='utf-8')!=content:
            raise ValueError('stale spill bank traces')
    else:
        for policy in POLICIES:
            print(policy,measure(policy,args.delay or 18,args.second,args.constant))
