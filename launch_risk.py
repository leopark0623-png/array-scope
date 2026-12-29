"""Bound a launch rule's finish and its slowdown under matched timing changes."""
from functools import lru_cache
from itertools import product
from typing import NamedTuple

from examples.fixed_launch import profile, sample, SPANS
from examples.latency_pair import gaps, serve


class Witness(NamedTuple):
    value: int
    phase: int
    cuts: tuple


def paired(d,k,job,p,budget=2,*,registered=False):
    """For each start, maximize finish and paired difference independently."""
    if type(budget) is not int or not 0<=budget<=2:
        raise ValueError('expected zero to two changes')
    work = gaps(d,k,job,p)
    end = len(work)-1
    period = len(p.latency)

    def advance(index,t):
        for mask in work[index]:
            t = serve(t,mask)+1
        return index,t

    @lru_cache(None)
    def step(state,phase):
        index,t = state
        due = t+p.latency[(t+phase)%period]
        accepted = serve(due,p.response)
        refill = not work[index+1] and p.mode=='elastic'
        return advance(index+1,accepted+int(not refill))

    @lru_cache(None)
    def finish(state,phase):
        if state[0]==end:
            return state[1]
        return finish(step(state,phase),phase)

    @lru_cache(None)
    def visit(a,b,phase,left):
        # State time is the next grant, or the final count once committed.
        if not left or (a[0]==end and b[0]==end):
            t = finish(b,phase)
            return (t,()),(t-finish(a,phase),())
        clock = min(t for index,t in (a,b) if index!=end)
        best = [None,None]
        for shift in range(period):
            new = (phase+shift)%period
            def move(state):
                if state[0]==end or state[1]!=clock:
                    return state
                return step(state,new)
            result = visit(move(a),move(b),new,left-int(bool(shift)))
            for key,(value,cuts) in enumerate(result):
                if best[key] is None or value>best[key][0]:
                    best[key] = value,(((clock,shift),)+cuts if shift else cuts)
        return tuple(best)

    reference = advance(0,2)
    rows = []
    for start in range(2,11 if registered else 10):
        candidate = advance(0,start)
        by_phase = [visit(reference,candidate,j,budget) for j in range(period)]
        rows.append(tuple(max(Witness(r[q][0],j,r[q][1]) for j,r in enumerate(by_phase))
                          for q in range(2)))
    for fn in (visit,finish,step):
        fn.cache_clear()
    return rows


def table(d,k,job,budget=2):
    return [paired(d,k,job,profile(0,i),budget) for i in range(5)]


class Rule(NamedTuple):
    finish: int
    loss: int
    mask: int
    delay: int


def masks():
    """All depth-three stopping trees, excluding unreachable set bits."""
    for m in range(128):
        if all(not (m>>n & 1) or m>>((n-1)//2) & 1 for n in range(1,7)):
            yield m


def outcomes(mask,delay,data,*,registered=False):
    for i,g in product(range(5),SPANS):
        bits,elapsed = sample(mask,profile(0,i),g,offset=int(registered))
        yield data[i][elapsed+delay-1],i,g,bits


def rules(data,*,registered=False):
    """A single tree and delay must serve every hidden alignment and wait."""
    results = []
    for mask in masks():
        for delay in (1,2,3):
            rows = [v for v,*_ in outcomes(mask,delay,data,registered=registered)]
            peak,loss = [max(w.value for w in col) for col in zip(*rows)]
            results.append(Rule(peak,max(0,loss),mask,delay))
    return sorted(results)


def select(scores,cap):
    if type(cap) is not int or cap<0:
        raise ValueError('expected nonnegative integer clock allowance')
    feasible = [r for r in scores if r.loss<=cap]
    if not feasible:
        raise ValueError('no rule meets this allowance')
    return min(feasible)


def frontier(scores):
    """Keep one reproducible representative of each undominated point."""
    best = []
    for r in sorted(scores,key=lambda r:(r.loss,r.finish,r.mask,r.delay)):
        if not best or r.finish<best[-1].finish:
            best.append(r)
    return best


def main():
    import argparse
    import json
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('side',type=int,choices=(2,3,4))
    cli.add_argument('k',type=int,choices=range(1,6))
    cli.add_argument('job',choices=('row','column'))
    cli.add_argument('cap',type=int,help='maximum extra clocks over the immediate run')
    cli.add_argument('--changes',type=int,choices=(0,1,2),default=2)
    args = cli.parse_args()
    if args.cap<0:
        cli.error('cap must be nonnegative')
    data = table(args.side,args.k,args.job,args.changes)
    scores = rules(data)
    chosen = select(scores,args.cap)
    result = dict(selected=chosen._asdict(),frontier=[x._asdict() for x in frontier(scores)])
    for q,key in enumerate(('finish_case','loss_case')):
        (peak,loss),i,g,bits = max(outcomes(chosen.mask,chosen.delay,data),key=lambda x:x[0][q].value)
        witness = (peak,loss)[q]
        result[key] = dict(ready=i,waits=g,samples=bits,**witness._asdict())
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
