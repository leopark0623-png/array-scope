"""Pick one static tile order before an adversary assigns memory waits."""
import argparse
from functools import lru_cache
import json
from math import factorial

from bounds import Scheduler, allocate, bound


def extend(model, tags, tile, window, limit):
    """Charge only exposed reads. Computation and stores are prepaid."""
    a,b = model.pairs[tile]
    x,y = (0 if t in tags else model.volumes[t] for t in (a,b))
    updated = tuple(t for t in tags if t != a and t != b)+(a,b)
    reads = model.beats(x)+model.beats(y)
    room = model.space if window else 0
    if room < x:
        fit = room//model.width
    elif room < x+y:
        fit = model.beats(x)+(room-x)//model.width
    else:
        fit = reads
    # At or beyond saturation every extra wait becomes visible.
    exposed = reads if fit >= window else reads-fit
    group = (fit*limit,window-fit) if fit < window else (0,0)
    return updated[-model.capacity:],x+y,reads-min(window,fit),exposed*limit,group


def solve(model, read_limit, write_limit, budget):
    if type(budget) is not int or not 0 <= budget <= 4096:
        raise ValueError('budget must be an integer in [0, 4096]')
    if model.period != 1 or model.count > 8:
        raise ValueError('expected at most eight tiles without periodic masks')
    initial = model.solve()['selected']
    nominal = bound(model,initial['path'],read_limit,write_limit,budget)
    nominal['read_bytes'] = initial['read_bytes']
    best = nominal['maximum'],nominal['baseline'],initial['read_bytes'],tuple(initial['path'])
    stats = dict(permutations=factorial(model.count),transitions=0,merged=0,
                 pruned=0,peak_layer=1,finalists=0)

    @lru_cache(maxsize=1024)
    def cost(open_cap, groups):
        # Pay free-of-slack groups first. Moving a wait to one of them
        # increases the objective by one and costs at most one elsewhere.
        left = min(budget-open_cap,sum(c for c,_ in groups))
        if not left:
            return open_cap
        caps,slacks = zip(*groups)
        return open_cap+allocate(list(caps),list(slacks),left)[0]

    full = (1<<model.count)-1
    base = sum(model.windows)+sum(model.stores)
    free = min(budget,write_limit*sum(model.stores))
    layer = {(full,(),free,()):(base,0,())}
    for _ in range(model.count):
        following = {}
        for (mask,tags,open_cap,groups),(base,traffic,path) in layer.items():
            window = model.windows[path[-1]] if path else 0
            todo = mask
            while todo:
                bit = todo & -todo
                todo ^= bit
                tile = bit.bit_length()-1
                stats['transitions'] += 1
                cache,size,delay,cap,group = extend(model,tags,tile,window,read_limit)
                new_cap = min(budget,open_cap+cap)
                candidate = base+delay,traffic+size,path+(tile,)
                # All stores and compute windows are already included.
                # No suffix can reduce exposed cost, bytes or path rank.
                if (base+delay+new_cap,*candidate) >= best:
                    stats['pruned'] += 1
                    continue
                new_groups = groups
                if new_cap == budget:
                    new_groups = ()
                elif group[1] < min(group[0],budget-new_cap):
                    new_groups = tuple(sorted(groups+(group,)))
                key = mask^bit,cache,new_cap,new_groups
                if key in following:
                    stats['merged'] += 1
                    if following[key] <= candidate:
                        continue
                following[key] = candidate
        layer = following
        stats['peak_layer'] = max(stats['peak_layer'],len(layer))
    stats['finalists'] = len(layer)
    for (_,_,open_cap,groups),candidate in layer.items():
        worst = candidate[0]+cost(open_cap,groups)
        best = min(best,(worst,*candidate))
    stats['profiles_evaluated'] = cost.cache_info().misses
    selected = bound(model,best[3],read_limit,write_limit,budget)
    selected['read_bytes'] = model.score(best[3])[1]
    if (selected['maximum'],selected['baseline'],selected['read_bytes']) != best[:3]:
        raise RuntimeError('route and fixed-order witness disagree')
    return dict(nominal=nominal,selected=selected,search=stats)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    for dimension in 'mkn':
        parser.add_argument(dimension,type=int)
    for name,default in dict(size=4,cache=2,bandwidth=8,stage=0,stalls=0).items():
        parser.add_argument('--'+name,type=int,default=default)
    for flag in ('read-limit','write-limit','budget'):
        parser.add_argument('--'+flag,type=int,required=True)
    args = vars(parser.parse_args())
    r,w,b = (args.pop(k) for k in ('read_limit','write_limit','budget'))
    try:
        print(json.dumps(solve(Scheduler(**args),r,w,b),indent=2))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
