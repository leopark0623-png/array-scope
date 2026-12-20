"""Exact tradeoffs between allocated payload, read traffic and worst-case time."""
import argparse
from copy import copy
from itertools import permutations
import json
from math import factorial

from bounds import Scheduler, bound
from sizing import thresholds


def footprint(model, path):
    """Peak valid cache payload at tile boundaries and cumulative input traffic."""
    tags = []
    peak = traffic = 0
    for tile in path:
        pair = model.pairs[tile]
        traffic += sum(model.volumes[t] for t in pair if t not in tags)
        tags = ([t for t in tags if t not in pair]+list(pair))[-model.capacity:]
        peak = max(peak,sum(model.volumes[t] for t in tags))
    return peak,traffic


def frontier(model, capacity, read_limit, write_limit, budget):
    """Return one representative per nondominated point. Caller model is immutable here."""
    if type(capacity) is not int or capacity < 0:
        raise ValueError('capacity must be a nonnegative byte count')
    if type(budget) is not int or not 0 <= budget <= 4096:
        raise ValueError('budget must be an integer from 0 to 4096')
    if model.count>6 or model.period!=1:
        raise ValueError('use up to six tiles without periodic masks')
    if any(type(v) is not int or not 0<=v<=63 for v in (read_limit,write_limit)):
        raise ValueError('per-beat waits must be integers from 0 to 63')

    width = max(model.volumes.values())
    trial = copy(model)
    configs = []
    for slots in range(2,min(model.capacity,len(model.volumes),capacity//width)+1):
        trial.space = min(model.space,capacity-slots*width)
        for stage in thresholds(trial):
            configs.append((slots*width+stage,slots,stage))
    work = len(configs)*factorial(model.count)
    if work > 100000:
        raise ValueError('over 100000 candidates, reduce stage, slots or tile count')
    # Process in ascending storage order. An earlier design with no more traffic
    # or time is enough to discard a later one. Resolve equal-size ties first.
    winners = []
    best_time = {}
    for size in sorted({entry[0] for entry in configs}):
        local = {}
        for allocated,slots,stage in configs:
            if allocated != size:
                continue
            trial.capacity,trial.space = slots,stage
            for path in permutations(range(model.count)):
                peak,traffic = footprint(trial,path)
                result = bound(trial,path,read_limit,write_limit,budget)
                rank = result['maximum'],result['baseline'],slots,stage,path
                if traffic not in local or rank < local[traffic][0]:
                    local[traffic] = rank,dict(allocated=size,slots=slots,stage=stage,
                                              peak_cache=peak,read_bytes=traffic,**result)
        for traffic in sorted(local):
            _,point = local[traffic]
            if any(t<=traffic and v<=point['maximum'] for t,v in best_time.items()):
                continue
            best_time[traffic] = point['maximum']
            winners.append(point)
    return dict(slot_bytes=width,candidates=work,frontier=winners)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    for dimension in 'mkn':
        parser.add_argument(dimension,type=int)
    for name,default in dict(size=4,bandwidth=8,stalls=0).items():
        parser.add_argument('--'+name,type=int,default=default)
    parser.add_argument('--max-cache',dest='cache',type=int,default=128)
    parser.add_argument('--max-stage',dest='stage',type=int,default=4096)
    for name in ('capacity','read-limit','write-limit','budget'):
        parser.add_argument('--'+name,required=True,type=int)
    args = vars(parser.parse_args())
    options = [args.pop(k) for k in ('capacity','read_limit','write_limit','budget')]
    try:
        print(json.dumps(frontier(Scheduler(**args),*options),indent=2))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
