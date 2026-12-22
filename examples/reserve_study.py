"""Bounded interruptions on a shared return port. All inputs are synthetic."""
import argparse
import csv
import io
import json
from itertools import combinations
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.guard_study import args, A, B, K
from verify import recycle, residency, stores
from verify.edges import require

POLICIES = ('batch','slack','reserve1','reserve2')
DEADLINE = 31


def schedules(period,count,cuts):
    """Offline search. Maximize original transfers before the final offer.

    This small fixture starts at edge 19 with one due read. The first copy
    wins its tie. Before a reset, issue at the end of each edge up to two
    credits. Reload after a reset cannot finish inside this 13-edge window.
    """
    def search(t,left,pending,held,path):
        if t>DEADLINE:
            return
        if t in cuts:
            yield from search(t+1,left,pending,held,path+'X')
            return
        choices = [held] if held else (['C','R'] if pending else ['C'])
        for grant in choices:
            if grant=='C' and left==1:
                yield path+'F'
                continue
            ready = (t-18)%period==0
            backlog = pending-int(ready and grant=='R')
            if not cuts or t<cuts[0]:
                backlog = min(2,backlog+1)
            yield from search(t+1,left-int(ready and grant=='C'),backlog,
                              None if ready else grant,path+(grant if ready else grant.lower()))

    yield from search(19,count,1,'C','')


def oracle(period,count,cuts):
    return max(schedules(period,count,cuts),default='',key=lambda path:path.count('R'))


def stimulus(period,count,cuts,policy):
    require(period in (2,3,4) and count in (3,4,5) and policy in POLICIES,
            'choose period 2..4, copies 3..5 and a supported policy')
    return burst_input(period,count,cuts,policy)


def burst_input(period,count,cuts,policy):
    require(len(cuts)<=2 and list(cuts)==sorted(set(cuts)) and
            all(19<=t<=31 for t in cuts),'use up to two increasing reset edges in 19..31')
    mask = ''.join('1' if i==18%period else '0' for i in range(period))
    case = args(13,3,(1,),mask)
    case[case.index('--reset-list')+1] = ','.join(map(str,[0,*cuts]))
    case += ['--echo','1','--echo-delay','1','--echo-count',str(count),'--echo-policy']
    if policy.startswith('reserve'):
        case += ['reserve','--reset-budget',policy[-1]]
    elif policy=='paced':
        case += ['paced','--reset-budget','2']
    else:
        case += [policy]
    # The initial reset replaces generation zero. Distinguish all subsequent
    # jobs numerically so an old result cannot masquerade as the final one.
    raw = ''
    for j in range(-1,len(cuts)+1):
        values = A.copy()
        values[0] += j if j>=0 else 3
        raw += f'1 {K} 1\n'+' '.join(map(str,values))+'\n'+'\n'.join(map(str,B))+'\n'
    return raw,case


def capture(binary,period,count,cuts,policy):
    return checked_capture(binary,*stimulus(period,count,cuts,policy),cuts)


def checked_capture(binary,raw,case,cuts):
    proc = subprocess.run([binary,*case],input=raw,capture_output=True,text=True,timeout=15)
    if proc.returncode:
        require(proc.returncode==2 and not proc.stdout and
                'echo first offer exceeds lifetime' in proc.stderr,proc.stderr)
        return '',None
    run = json.loads(proc.stdout)
    jobs = stores.jobs_from(raw,len(cuts)+2)
    recycle.check(run)
    require(not residency.check(run,jobs)['mismatches'],'wrong operands')
    audit = stores.audit(run,jobs)
    require(not any(audit[k] for k in ('first_store','visible_errors','snapshot_drift')),
            'store mismatch')
    require(run['c']==[[-77568+127*len(cuts)]],'wrong final generation')
    letters = {'take':'R','drop':'R','hold':'r','hold-old':'r','discard':'C','hold-copy':'c'}
    events = {t:letters[action] for t,action,*_ in run['wire'] if action in letters}
    last = run['echo']['windows'][-1][0]
    require(run['echo']['saved']==18 and last<=DEADLINE and events[last] in 'Cc',
            'unexpected burst alignment')
    path = ''.join('X' if t in cuts else events[t] for t in range(19,last))+'F'
    return path,run


def sweep(binary):
    for period in (2,3,4):
        for count in (3,4,5):
            for size in range(3):
                for cuts in combinations(range(19,32),size):
                    valid = list(schedules(period,count,cuts))
                    best = max(valid,default='',key=lambda path:path.count('R'))
                    results = []
                    for policy in POLICIES:
                        path,_ = capture(binary,period,count,cuts,policy)
                        if path:
                            require(path in valid,'grant sequence absent from offline search')
                        elif policy in ('batch','reserve2') or (policy=='reserve1' and size<=1):
                            require(not best,'avoidable deadline miss')
                        results.append(path)
                    yield [period,count,*(list(cuts)+[0]*(2-size)),best,*results]


def outputs(binary):
    rows = list(sweep(binary))
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['period','copies','reset_a','reset_b','offline',*POLICIES])
    writer.writerows(rows)
    yield 'reserve.csv',out.getvalue()
    yield '../reserve.html',(HERE/'reserve.template').read_text().replace(
        'RESERVE_DATA',json.dumps(rows,separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--capture',nargs=4,metavar=('PERIOD','COPIES','RESETS','POLICY'))
    opts = parser.parse_args()
    exe = ROOT/'build/arrayscope'
    if opts.capture:
        p,n,reset,policy = opts.capture
        try:
            cuts = () if reset=='none' else tuple(map(int,reset.split(',')))
            path,run = capture(exe,int(p),int(n),cuts,policy)
        except ValueError as exc:
            parser.error(str(exc))
        if not path:
            parser.error('missed deadline' if oracle(int(p),int(n),cuts) else 'no feasible schedule')
        print(json.dumps(run))
    else:
        for name,content in outputs(exe):
            path = HERE/name
            if opts.check:
                require(path.read_bytes()==content.encode(),f'{name} differs')
                print('Verified',name)
            else:
                path.write_bytes(content.encode())
