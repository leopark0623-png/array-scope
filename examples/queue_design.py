"""Choose a panel depth and a response buffer size under one 2 KiB budget."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.split_k import matrices
from verify.split_k import run, expected, compare

# The bound assumes an 8x384 by 384x8 tile, B first, delay 8 and all masks open.
def lower(depth, slots):
    def fill(width):
        # Zero-indexed last request. A slot needs 8 cycles to return data,
        # one to install and one more edge to allocate again.
        groups, offset = divmod(2*width-1, slots)
        return groups*max(slots,10)+offset+10

    widths = [min(depth,384-t) for t in range(0,384,depth)]
    count = len(widths)
    # Measured in eight-byte pairs. Spilled pairs cross each boundary twice.
    missing = max(0,2*depth+slots+32-256)
    transfers = 2*missing*(count-1)
    merge_and_publish = 32*(count+1)
    windows = sum(max(old+14,fill(new)) for old,new in zip(widths,widths[1:]))
    return fill(depth)+windows+widths[-1]+14+merge_and_publish+transfers


def audited(a,b,d,slots,delays=(8,),ready='1',reset=-1,mode='dual',masks=('1','1','1'),budget=2048):
    args = (a,b,d,budget,masks,reset)
    opts = dict(refill=mode,queue=(slots,delays,ready))
    result = run(*args,**opts)
    compare(result,expected(*args,**opts))
    return result


def search(a,b):
    order = sorted((lower(d,q),d,q) for d in range(1,129) for q in range(1,33)
                   if 2*d+q<=256)
    best = float('inf')
    examined = {}
    for bound,d,q in order:
        if bound>best:
            break
        job = audited(a,b,d,q)
        if job['cycles']<bound:
            raise ValueError('invalid lower bound')
        best = min(best,job['cycles'])
        examined[d,q] = job['cycles']
    winners = sorted([d,q] for (d,q),cost in examined.items() if cost==best)
    return dict(feasible=len(order),examined=len(examined),best=best,winners=winners), examined


def generate():
    a,b = matrices()
    stats,checked = search(a,b)
    print(stats,flush=True)
    # Separate validation of the pruning rule. Simulate even the points it skipped.
    answer = [sum(x*y for x,y in zip(row,col)) for row in a for col in zip(*b)]
    grid = []
    clocks = 0
    for d in range(1,129):
        costs = []
        for q in range(1,min(32,256-2*d)+1):
            job = run(a,b,d,2048,trace=False,refill='dual',queue=(q,(8,),'1'))
            cost = job['cycles']
            clocks += cost
            if (job['c']!=answer or cost<lower(d,q) or cost<stats['best'] or
                (cost==stats['best'])!=([d,q] in stats['winners']) or
                checked.get((d,q),cost)!=cost):
                raise ValueError((d,q,cost))
            costs.append(cost)
        grid.append(costs)
    print(clocks,'summary clocks',flush=True)
    # Inspect the same depth with jitter, held responses and port contention.
    profiles = {}
    for name,delays,ready,mode in [('fixed',(8,),'1','dual'),('jitter',(13,2,8,1),'101','dual'),
                                    ('shared',(13,2,8,1),'101','shared')]:
        rows = []
        for q in range(1,33):
            job = audited(a,b,104,q,delays,ready,mode=mode)
            held = sum(e[0]=='Q' and e[6]>=0 and not e[7] for e in job['events'])
            rows.append([job['cycles'],job['bytes']['W']+job['bytes']['R'],held])
        profiles[name] = rows
        print(name,min((r[0],q) for q,r in enumerate(rows,1)),rows[7],rows[15],rows[-1])
    # Two outstanding old requests, a held response, and a partial buffer at reset.
    small = ([[2,3,4,5,6,7,8,9,10,11]],[[x] for x in range(1,11)])
    witness = audited(*small,9,4,(7,1,3,1),'001',reset=6,budget=64)
    return dict(search=stats,grid=grid,profiles=profiles,witness=witness)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    opts=parser.parse_args()
    data=generate()
    output='const design = '+json.dumps(data,separators=(',',':'))+';\n'
    path=Path(__file__).with_suffix('.js')
    if opts.check:
        if path.read_text()!=output:
            raise ValueError('stale queue design')
    else:
        with path.open('x') as f:
            f.write(output)
