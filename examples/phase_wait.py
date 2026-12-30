"""Compare issue policies with an earliest-arrival bound on the signed 3x3 job."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.order_replay import MATRIX, d, events
from examples.retry_modes import LOCAL, KEYS

BINARY = ROOT/'build/phase-wait'
POLICIES = ('immediate','exact','early','late')


def gates(phase):
    return (-1,phase,(phase-1)%64,(phase+1)%64)


def timeline(mask, delay, phase, gate, registered, learner=None, motion=None):
    """Calendar in absolute clocks. Gate 'best' searches issue times offline."""
    def due(t):
        slot = (phase+motion[1])%64 if motion and t>=motion[0] else phase
        return t + (delay if t%64==slot else 24)

    def ready(t):
        while mask[t%len(mask)]=='0':
            t += 1
        return t

    # Discard both cancelled grants in due order on a single port.
    first,second = sorted((due(13),due(27)))
    t = ready(max(second,ready(first)+1)) + int(registered)
    grants, replies, waits = [], [], []
    # Snake order, dimensions of the four output tiles.
    for h,w,reads in [(2,2,1),(2,1,1),(1,1,2),(1,2,0)]:
        for _ in range(3+max(h,w)-1):
            if gate=='best':
                # Beyond this interval even the minimum latency cannot improve.
                t = min(range(t,due(t)-24+1),key=due)
            # Re-evaluate a delayed update on the next eligible edge.
            while (learner.block(t) if learner else t%64==gate):
                waits.append(t)
                t += 1
            grants.append(t)
            first = due(t)
            t = ready(first)
            if learner:
                learner.observe(grants[-1],first,t)
            replies.append(t)
        t += min(h,w)-1  # trailing MAC diagonals
        for _ in range(h*w):
            t += 1+(1-t)%3  # next write READY at residue 2
        for _ in range(reads):
            t += 2-t%2
        t += 1
    return [t+(1-t%2),*grants,*replies,*waits]


def trace(mask,delay,phase,gate,registered):
    latency = [24]*64
    latency[phase] = delay
    run = d.replay(mask,latency,14,28,'all',MATRIX,4,d.EXE,'elastic',registered,
                   None if gate==-1 else gate)
    rows = events(run)
    return [run['transaction']['commit_cycle'], *[g for _,g,_ in rows],
            *[a for _,_,a in rows], *run.get('deferred_issues',[])]


def batch(mask,keys):
    request = ''.join(f'{mask} {delay} {p} {g}\n'
                      for delay,p in keys for g in gates(p))
    rows = subprocess.check_output([BINARY],input=request,text=True,timeout=300).splitlines()
    d.require(len(rows)==len(keys)*8,'incomplete batch')
    return iter([int(v) for v in line.split()] for line in rows)


def sweep(task):
    mask,full = task
    rows = batch(mask,KEYS)
    totals = [[0,0,0,0,0,0] for _ in POLICIES]
    count = 0
    for delay,p in KEYS:
        base = {}
        for i,gate in enumerate(gates(p)):
            for reg in (False,True):
                got = next(rows)
                expected = timeline(mask,delay,p,gate,reg)
                case = mask,delay,p,gate,reg
                d.require(got==expected,(case,got,expected))
                if full and delay in (25,64):
                    d.require(trace(*case)==got,('full trace',case))
                    count += 1
                if i==0:
                    base[reg] = got[0]
                if i==1:
                    d.require(got[0]==timeline(mask,delay,p,'best',reg)[0],('bound',case))
                delta = got[0]-base[reg]
                stats = totals[i]
                stats[1+(delta>0)-(delta<0)] += 1
                stats[3] += len(got)-31
                stats[4] = min(stats[4],delta)
                stats[5] = max(stats[5],delta)
    print(mask,totals,flush=True)
    return totals,count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--traces',action='store_true',help='also replay every edge at delays 25 and 64')
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(sweep,[(m,args.traces) for m in LOCAL]))
    print('Policy / wins ties losses waits minimum_delta maximum_delta')
    for i,label in enumerate(POLICIES):
        cols = list(zip(*(stats[i] for stats,_ in results)))
        print(label,*map(sum,cols[:4]),min(cols[4]),max(cols[5]))
    print('Full traces',sum(n for _,n in results))


if __name__=='__main__':
    main()
