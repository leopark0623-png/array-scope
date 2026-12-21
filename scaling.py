"""Exact cold-start profiles over input budgets for three regular tile routes."""
from collections import Counter
import argparse
import json


def check(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'expected an integer in [{low}, {high}]')


def ceildiv(n, d):
    return (n+d-1)//d


def geometry(m, k, n, p, width, order):
    """Tag ranks before either lookup give hit thresholds for every cache size."""
    shape = (m,n) if order != 'col' else (n,m)
    stack = []
    previous = compute = store = clipped = wave = 0
    events = Counter()
    for i in range(0,shape[0],p):
        cols = range(0,shape[1],p)
        if order == 'snake' and i//p % 2:
            cols = reversed(cols)
        for j in cols:
            r,c = (j,i) if order == 'col' else (i,j)
            h,w = min(p,m-r),min(p,n-c)
            tags = (r,~c)  # nonnegative A, negative B
            a,b = (stack.index(t)+1 if t in stack else 129 for t in tags)
            events[a,b,h*k,w*k,previous] += 1
            for t in tags:
                if t in stack:
                    stack.remove(t)
                stack.insert(0,t)
            previous = k+h+w-2
            compute += previous
            clipped += (p*p-h*w)*previous
            wave += h*w*(h+w-2)
            store += ceildiv(4*h*w,width)
    return events,dict(compute=compute,store=store,clipped=clipped,wave=wave)


def profiles(m,k,n,p,width,budget):
    """One best design per latency breakpoint. Stage only complete beats."""
    for x in (m,k,n):
        check(x,1,128)
    check(p,1,16)
    check(width,1,65536)
    check(budget,0,10**9)
    slot = p*k
    candidates = {}
    for order in ('snake','row','col'):
        events,base = geometry(m,k,n,p,width,order)
        # Slot counts strictly between hit thresholds cannot improve service.
        limits = {2} | {rank for e in events for rank in e[:2] if 2 < rank <= 128}
        for slots in sorted(limits):
            cap = min(budget-slots*slot,4096)
            if cap < 0:
                break
            gain = Counter()
            reads = beats = 0
            for (a,b,x,y,window),count in events.items():
                offset = 0
                for rank,size in ((a,x),(b,y)):
                    if rank <= slots:
                        continue
                    reads += count*size
                    beats += count*ceildiv(size,width)
                    for start in range(0,size,width):
                        offset += min(width,size-start)
                        if window <= 0 or offset > cap:
                            break
                        gain[offset] += count
                        window -= 1
                    # Keep charging raw reads after the window or space runs out.
                    # The offset only grows, so no blocked beat can be skipped.
            hidden = 0
            for stage in [0,*sorted(gain)]:
                hidden += gain[stage]
                used = slots*slot+stage
                load = beats-hidden
                cycles = load+base['compute']+base['store']
                rank = cycles,reads,slots,order
                if used not in candidates or rank < candidates[used][0]:
                    candidates[used] = rank,dict(p=p,used=used,slots=slots,stage=stage,
                        order=order,reads=reads,load=load,hidden=hidden,cycles=cycles,**base)
    result = []
    for size,(_,item) in sorted(candidates.items()):
        if not result or item['cycles'] < result[-1]['cycles']:
            result.append(item)
    return result


def best(m,k,n,width,budget):
    return [curve[-1] for p in range(1,17) if (curve:=profiles(m,k,n,p,width,budget))]


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('m','k','n','width','budget'):
        parser.add_argument(key,type=int)
    try:
        print(json.dumps(best(**vars(parser.parse_args())),indent=2))
    except ValueError as error:
        parser.error(str(error))
