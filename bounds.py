"""Tight fixed-route latency under per-beat and job-wide wait limits."""
import argparse
from collections import deque
import json

from phase import Scheduler


def groups(model, path):
    """Return the zero-wait time and disjoint groups of read/write beats."""
    path = tuple(path)
    if model.period != 1:
        raise ValueError('use a model without periodic masks')
    if any(type(t) is not int for t in path) or sorted(path) != list(range(model.count)):
        raise ValueError('expected a permutation of tile IDs')
    window = reads = writes = baseline = 0
    tags = []
    result = []
    for tile in path:
        pair = model.pairs[tile]
        sizes = []
        for tag in pair:
            if tag not in tags:
                volume = model.volumes[tag]
                sizes.extend(min(model.width,volume-i) for i in range(0,volume,model.width))
        tags = ([x for x in tags if x not in pair]+list(pair))[-model.capacity:]
        space = model.space if window else 0
        fit = 0
        for size in sizes:
            if size > space:
                break
            space -= size
            fit += 1
        if fit:
            result.append(('read',reads,fit,max(0,window-fit)))
        if fit < len(sizes):
            result.append(('read',reads+fit,len(sizes)-fit,0))
        reads += len(sizes)
        stores = model.stores[tile]
        baseline += len(sizes)-min(window,fit)+model.windows[tile]+stores
        window = model.windows[tile]
        writes += stores
    result.append(('write',0,writes,0))
    return baseline,result,reads,writes


def allocate(caps, slacks, budget):
    """Maximize exposed delay. Each group pays its slack only once."""
    if budget == sum(caps):
        return sum(max(0,c-s) for c,s in zip(caps,slacks)),caps.copy()
    if budget > 4096:
        raise ValueError('partial budgets support up to 4096 blocked clocks')
    dp = [0]*(budget+1)
    history = []
    for cap,slack in zip(caps,slacks):
        # Assign x > slack clocks to this group. For b available, maximize
        # dp[j]-j over j=b-x in [b-cap,b-slack-1] with a monotone deque.
        choices = [0]*(budget+1)
        updated = dp.copy()
        candidates = deque()
        if cap > slack:
            for b in range(slack+1,budget+1):
                j = b-slack-1
                while candidates and candidates[0] < b-cap:
                    candidates.popleft()
                while candidates and dp[candidates[-1]]-candidates[-1] <= dp[j]-j:
                    candidates.pop()
                candidates.append(j)
                x = b-candidates[0]
                gain = dp[b-x]+x-slack
                if gain > dp[b]:
                    updated[b] = gain
                    choices[b] = x
        history.append(choices)
        dp = updated
    left = budget
    amounts = []
    for row in reversed(history):
        amounts.append(row[left])
        left -= amounts[-1]
    amounts.reverse()
    # Monotonicity permits spending any leftover budget in hidden slots.
    for i,cap in enumerate(caps):
        add = min(cap-amounts[i],left)
        amounts[i] += add
        left -= add
    return dp[budget],amounts


def bound(model, path, read_limit, write_limit, budget=None):
    for limit in (read_limit,write_limit):
        if type(limit) is not int or not 0 <= limit <= 63:
            raise ValueError('wait limits must be integers from 0 to 63')
    if budget is not None and (type(budget) is not int or budget < 0):
        raise ValueError('expected a nonnegative integer budget')
    path = tuple(path)
    baseline,blocks,reads,writes = groups(model,path)
    limits = dict(read=read_limit,write=write_limit)
    caps = [limits[k]*count for k,_,count,_ in blocks]
    slack = [s for _,_,_,s in blocks]
    spent = sum(caps) if budget is None else min(budget,sum(caps))
    extra,amounts = allocate(caps,slack,spent)
    waits = dict(read=[0]*reads,write=[0]*writes)
    for (kind,start,count,_),amount in zip(blocks,amounts):
        for j in range(start,start+count):
            waits[kind][j] = min(amount,limits[kind])
            amount -= waits[kind][j]
    return dict(path=list(path),baseline=baseline,maximum=baseline+extra,
                blocked=spent,hidden=spent-extra,read_waits=waits['read'],
                write_waits=waits['write'])


def suffix(result):
    return '\n'.join(' '.join(map(str,result[k])) for k in ('read_waits','write_waits'))+'\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    for dim in 'mkn':
        parser.add_argument(dim,type=int)
    for name,default in dict(size=4,cache=2,bandwidth=8,stage=0,stalls=0).items():
        parser.add_argument('--'+name,type=int,default=default)
    parser.add_argument('--path',help='comma-separated tile IDs, default row order')
    parser.add_argument('--read-limit',type=int,required=True)
    parser.add_argument('--write-limit',type=int,required=True)
    parser.add_argument('--budget',type=int)
    parser.add_argument('--emit-waits',action='store_true')
    args = vars(parser.parse_args())
    route = args.pop('path')
    emit = args.pop('emit_waits')
    r,w,b = (args.pop(k) for k in ('read_limit','write_limit','budget'))
    try:
        model = Scheduler(**args)
        path = range(model.count) if route is None else list(map(int,route.split(',')))
        result = bound(model,path,r,w,b)
    except ValueError as exc:
        parser.error(str(exc))
    print(suffix(result) if emit else json.dumps(result,indent=2),end='' if emit else '\n')


if __name__ == '__main__':
    main()
