"""Bound a corner job under two cumulative changes to a periodic delay table."""
import argparse
from collections import Counter
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.latency_step import profile
from examples.plan_check import observe, require


def gaps(d,k,extension,p):
    """List the port work before, between and after grants, in clock order."""
    if not (2<=d<=4 and 1<=k<=5 and extension in ('column','row')):
        raise ValueError('expected side 2..4, K 1..5 and a row or column job')
    parts = [[]]
    rows,cols = (d+1,d+2) if extension=='column' else (d+2,d+1)
    prev_row = prev_col = None
    for y,x in ((0,0),(0,d),(d,d),(d,0)):
        h,w = min(d,rows-y),min(d,cols-x)
        if y!=prev_row:
            parts[-1].extend([p.read]*len(range(0,h*k,2)))
        if x!=prev_col:
            parts[-1].extend([p.read]*len(range(0,w*k,2)))
        prev_row,prev_col = y,x
        for diagonal in range(h+k+w-2):
            if p.stalls and diagonal%5==2:
                parts[-1].append('1')
            # Count actual panel addresses per bank, including clipped tiles.
            hits = Counter()
            for r in range(h):
                q = diagonal-r
                if 0<=q<k:
                    hits['A',(r*k+q)%2] += 1
            for c in range(w):
                q = diagonal-c
                if 0<=q<k:
                    hits['B',(q*w+c)%2] += 1
            if not hits:
                parts[-1].append('1')
            else:
                for _ in range(max(hits.values())):
                    parts.append([])
        parts[-1].extend([p.write]*(2*h*w))
    parts[-1].append(p.commit)
    return parts


def serve(t,bits):
    while bits[t%len(bits)]=='0':
        t += 1
    return t


def search(p,d=4,k=5,extension='column',start=2):
    """Return (end, steps) for each budget 0..2. Start is the load clock."""
    work = gaps(d,k,extension,p)
    period = len(p.latency)

    def advance(n,t):
        for mask in work[n]:
            t = serve(t,mask)+1
        return t

    @lru_cache(None)
    def visit(n,grant,phase,left):
        if n==len(work)-1:
            return grant,()
        choices = []
        for shift in range(period if left else 1):
            offset = (phase+shift)%period
            delay = p.latency[(grant+offset)%period]
            accepted = serve(grant+delay,p.response)
            refill = p.mode=='elastic' and not work[n+1]
            nxt = advance(n+1,accepted+int(not refill))
            end,cuts = visit(n+1,nxt,offset,left-int(shift!=0))
            if shift:
                cuts = ((grant,shift),)+cuts
            choices.append((end,cuts))
        return max(choices,key=lambda v:(v[0],-len(v[1]),v[1]))

    first = advance(0,start)
    results = [visit(0,first,0,b) for b in range(3)]
    visit.cache_clear()
    return results


def options(cuts):
    if len(cuts)>2:
        raise ValueError('at most two steps')
    return dict(zip(('latency_step','latency_step2'),cuts))


def replay(p,job,cuts):
    log = []
    cost = observe(4,5,p,job,program='00' if job=='row' else '01',rom='dag',
                   decision_delay=1,packet_log=log,**options(cuts))
    return dict(end=cost[0],cuts=cuts,log=log)


def enumerate_pairs(p,job):
    """Slower reference. Recompute the grant list after every first step."""
    from corner_plan import estimate

    def plan(*cuts):
        events = []
        end = estimate(4,5,job,p,decision_delay=1,events=events,**options(cuts)).cycles
        return end,[e[1] for e in events if e[0]=='packet']

    base,grants = plan()
    one = two = base
    count = 0
    for n,t in enumerate(grants):
        for s in range(1,len(p.latency)):
            first = t,s
            end,new = plan(first)
            require(new[:n+1]==grants[:n+1] and len(new)==len(grants),'changed prefix')
            one = max(one,end)
            for u in new[n+1:]:
                for r in range(1,len(p.latency)):
                    t2 = estimate(4,5,job,p,decision_delay=1,latency_step=first,
                                  latency_step2=(u,r)).cycles
                    two = max(two,t2)
                    count += 1
    return [base,one,max(one,two)],count


def sweep(grid=False):
    cases = []
    for job in ('column','row'):
        count = 0
        worst = [0]*3
        for j,i in product(range(4),range(5)):
            p = profile(j,i)
            results = search(p,extension=job)
            times = [t for t,_ in results]
            if grid:
                reference,pairs = enumerate_pairs(p,job)
                require(reference==times,f'pair grid mismatch {job} {j} {i}')
                count += pairs
            worst = list(map(max,worst,times))
            runs = []
            for end,cuts in results:
                r = replay(p,job,cuts)
                require(r['end']==end and all(t in dict(r['log']) for t,_ in cuts),
                        f'replay mismatch {job} {j} {i} {cuts}')
                runs.append(r)
            case = dict(job=job,j=j,i=i,runs=runs)
            if (job,j,i)==('column',3,0):
                case['near'] = [replay(p,job,((59,2),(t,1))) for t in (604,605,606)]
                require([r['end'] for r in case['near']]==[658,676,658],'boundary changed')
            cases.append(case)
        require(worst==([628,658,676] if job=='column' else [644,662,674]),'bound changed')
        print(job,worst,'packets',len(runs[0]['log']),'C++ maxima',60,
              f'grid pairs {count}' if grid else '',flush=True)
    return cases


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--grid',action='store_true',help='also enumerate pairs with the corner planner')
    cli.add_argument('--write',action='store_true',help='update embedded replays')
    cli.add_argument('--boundary',type=int,choices=(604,605,606),help='move the second step')
    cli.add_argument('--replay',nargs=4,metavar=('JOB','LATENCY','READY','BUDGET'))
    args = cli.parse_args()
    if args.boundary is not None:
        if args.grid or args.write or args.replay:
            cli.error('use --boundary alone')
        print(json.dumps(replay(profile(3,0),'column',((59,2),(args.boundary,1)))))
    elif args.replay:
        job,j,i,b = args.replay
        if (args.grid or args.write or job not in ('row','column') or j not in list('0123')
                or i not in list('01234') or b not in list('012')):
            cli.error('use --replay row|column 0..3 0..4 0..2 alone')
        p = profile(int(j),int(i))
        end,cuts = search(p,extension=job)[int(b)]
        result = replay(p,job,cuts)
        require(result['end']==end,'wrong replay time')
        print(json.dumps(result))
    else:
        data = json.dumps(sweep(args.grid),separators=(',',':'))
        page = ROOT/'latency-pair.html'
        before,after = page.read_text().split('const cases=')
        generated = before+'const cases='+data+';'+after.split(';',1)[1]
        if args.write:
            page.write_text(generated)
        else:
            require(page.read_text()==generated,'stale two-step example')
