"""Find the minimum staging bytes meeting a worst-case deadline."""
import argparse
from copy import copy
import json

from minimax import Scheduler, solve


def thresholds(model):
    """All possible ends of a packed prefix of A then B, including cache hits."""
    points = {0}
    for a,b in set(model.pairs):
        x,y = model.volumes[a],model.volumes[b]
        for offset,size in ((0,x),(0,y),(x,y)):
            for i in range(0,size,model.width):
                points.add(offset+min(i+model.width,size))
    return sorted(p for p in points if p<=model.space)


def size_for(model,read_limit,write_limit,budget,deadline):
    if type(deadline) is not int or deadline<0:
        raise ValueError('expected a nonnegative integer deadline')
    points = thresholds(model)
    seen = {}

    def evaluate(stage):
        if stage not in seen:
            trial = copy(model)
            trial.space = stage
            winner = solve(trial,read_limit,write_limit,budget)['selected']
            seen[stage] = dict(stage=stage,**winner)
        return seen[stage]

    # At the sentinels -1 is infeasible and len(points) is feasible.
    lo,hi = -1,len(points)
    while hi-lo>1:
        mid = (hi+lo)//2
        if evaluate(points[mid])['maximum']<=deadline:
            hi = mid
        else:
            lo = mid
    first = evaluate(points[hi]) if hi<len(points) else None
    # A literal byte-level witness, including when the cap sits on a plateau.
    last = model.space if first is None else first['stage']-1
    miss = evaluate(last) if last>=0 else None
    if miss and miss['maximum']<=deadline:
        raise RuntimeError('inconsistent minimum capacity')
    return dict(deadline=deadline,cap=model.space,thresholds=len(points),
                evaluated=list(seen),first=first,last_miss=miss)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    for dimension in 'mkn':
        parser.add_argument(dimension,type=int)
    for name,default in dict(size=4,cache=2,bandwidth=8,stalls=0).items():
        parser.add_argument('--'+name,type=int,default=default)
    parser.add_argument('--max-stage',dest='stage',type=int,default=4096)
    for flag in ('read-limit','write-limit','budget','deadline'):
        parser.add_argument('--'+flag,type=int,required=True)
    args = vars(parser.parse_args())
    params = [args.pop(k) for k in ('read_limit','write_limit','budget','deadline')]
    try:
        print(json.dumps(size_for(Scheduler(**args),*params),indent=2))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
