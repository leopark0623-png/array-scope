"""Compare trial limits, order and first-tile fill prediction on paired streams."""
import json
from itertools import product
from pathlib import Path
from random import Random
import sys

from arm_history import audit, capture, order, run, workloads
from shape_sweep import matrix

PAGE = Path(__file__).resolve().parents[1]/'bounded-search.html'
CONFIGS = list(product((5,1),(0,1),(0,1))) + [(5,0,2),(1,0,2)]
PAUSE = 2


def shifted():
    # Fixed cross product. All opening shapes and read calendars differ
    # from the original sweep. Retain the three cold history contexts.
    left = {k[:2]:a for k,(a,_) in workloads()}
    shapes = ((1,3,1),(1,2,2),(2,2,1),(2,4,2))
    suffixes = (((3,1,2),(1,2,1)),((2,3,3),(3,1,1)),((1,4,3),(2,1,4)),
                ((4,2,3),(2,3,2)),((1,1,1),(3,4,3)))
    reads = ('01','001','01101','1000001','10110001')
    writes = ('1','010','1001','01011')
    readers = ('1','00001','0'*28+'1')
    for dims,tail,r,w,u in product(shapes,suffixes,reads,writes,readers):
        a,b = matrix(*dims)
        job = dict(left[2,2],a=a,b=b,read=r,write=w,reader_ready=u,
                   update=matrix(*tail[0]),replacement=matrix(*tail[1]))
        for key in left:
            yield (*key,dims,r,w,u,tail),(left[key],job)


def held_out():
    # New calendars for evaluating the rule after inspecting the two grids.
    rng = Random(323)
    left = {k[:2]:a for k,(a,_) in workloads()}

    def mask(period):
        count = rng.choice((1,2,period//2,period-1))
        ones = set(rng.sample(range(period),count))
        return ''.join('1' if i in ones else '0' for i in range(period))

    def shape():
        return rng.randint(1,4),rng.randint(1,5),rng.randint(1,5)

    for i in range(400):
        dims = rng.randint(1,2),rng.randint(1,5),rng.randint(1,2)
        tail = shape(),shape()
        r = mask(rng.choice((6,9,11,13,17)))
        w = mask(rng.choice((3,7,11)))
        u = mask(rng.choice((5,13,23,31)))
        a,b = matrix(*dims)
        job = dict(left[2,2],a=a,b=b,read=r,write=w,reader_ready=u,
                   update=matrix(*tail[0]),replacement=matrix(*tail[1]))
        for key in left:
            yield (*key,dims,r,w,u,tail),(left[key],job)


def experiment(check=None):
    report = {}
    for name,source in [('Original',workloads),('Shifted',shifted),('Held out',held_out)]:
        pairs,tags = order(dict(source()),'Cyclic')
        base = capture(pairs,PAUSE,-1,3,matrix=True,drain=True)
        validate = check(pairs,base,PAUSE) if check else None
        summaries,details = [],[]
        for config in CONFIGS:
            result = run(pairs,PAUSE,tags,3,1,'1000',search=config)
            rows,logs,info = result
            if validate:
                validate(config,result)
            data = list(audit(pairs,tags,3,1,base,result))
            if not summaries:
                reference = [x['end'] for x in data]
            delta = [t-x['end'] for t,x in zip(reference,data)]
            summaries.append(dict(config=config,saved=sum(x['fixed']-x['end'] for x in data),
                work=sum(x['work'] for x in data),trials=sum(map(len,logs.values())),
                cut=sum(bool(log) and log[-1][-1]==-1 for log in logs.values()),
                wins=sum(d>0 for d in delta),losses=sum(d<0 for d in delta)))
            details.append([dict(end=x['end'],work=x['work'],ready=info[k][15],
                                 pub=rows[k][0][2],trials=logs[k]) for k,x in zip(pairs,data)])
        # Keep the first regression for each variant, plus the largest
        # improvement and loss for each. Indices start at one.
        selected = set()
        for trace in details:
            diff = [t-x['end'] for t,x in zip(reference,trace)]
            for better in (True,False):
                ids = [i for i,d in enumerate(diff) if (d>0 if better else d<0)]
                if ids:
                    selected.update((ids[0],max(ids,key=lambda i:abs(diff[i]))))
        # Compare the one- and five-trial adaptive modes directly.
        deferred = [i for i,(long,short) in enumerate(zip(details[-2],details[-1]))
                    if short['pub']>long['pub']]
        if deferred:
            selected.add(deferred[0])
        if not selected:
            selected.add(0)
        keys = list(pairs)
        examples = [dict(pair=i+1,key=keys[i],arm=data[i]['arm'],fixed=data[i]['fixed'],
                         plans=[trace[i] for trace in details]) for i in sorted(selected)]
        report[name] = dict(count=len(pairs),fixedEdges=sum(x['fixed'] for x in data),
                            deferred=len(deferred),summaries=summaries,examples=examples)
    return report


def encode(report):
    return json.dumps(report,separators=(',',':'))


if __name__=='__main__':
    result = experiment()
    if sys.argv[1:]==['--json']:
        print(encode(result))
    else:
        for group,data in result.items():
            print(group,data['count'],data['fixedEdges'],data['deferred'])
            for row in data['summaries']:
                print(row)
