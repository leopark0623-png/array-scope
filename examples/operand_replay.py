"""Verify three explicit INT8 jobs, including two interrupted generations."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.shape_study import BASE, capture, measure
from verify.edges import require

FIXTURE = ROOT/'examples/operands.json'


def read_jobs(path):
    blocks = json.loads(path.read_text(encoding='utf-8'))
    require(type(blocks) is list and len(blocks)==3,'expected three generations')
    shape = None
    data = []
    for pair in blocks:
        require(type(pair) is list and len(pair)==2,'expected a pair of matrices')
        a,b = pair
        for matrix in pair:
            require(type(matrix) is list and matrix and
                    all(type(row) is list and row and len(row)==len(matrix[0]) for row in matrix),
                    'expected nonempty rectangular matrix')
        dims = len(a),len(b),len(b[0])
        require(len(a[0])==len(b) and shape in (None,dims),'incompatible matrix shapes')
        shape = dims
        data.append(tuple(v for row in a+b for v in row))
    # Case checks dimension bounds, exact integer types and signed byte range.
    return replace(BASE,shape=shape,data=tuple(data))


def compare(binary,base):
    jobs = [base,replace(base,skew='auto')]
    rows = []
    for case,t,_,lines in capture(binary,jobs):
        require(t is not None,'schedule rejected')
        costs = measure(case,t,lines)
        values = list(map(int,lines[-1].split()[2:]))
        rows.append((case,costs,values,lines))
    require(rows[0][2]==rows[1][2],'layout changed the product')
    return rows


def narrow(base):
    require(base.shape==(2,5,2),'slow-window replay requires 2 x 5 x 2')
    return replace(base,depth=1,width=2,first=4,second=20,
                   mask='0111111',stalls=1,shift=-1,delay=37)


def packets(c,g):
    """Decode the single tile from matrix coordinates, independently of reply IDs."""
    data = c.data[g]
    for wave in range(6):
        # Lanes 0,1 belong to A and lanes 2,3 belong to B.
        cells = []
        for lane in range(4):
            side,i = divmod(lane,2)
            q = wave-i
            if 0<=q<5:
                x = 2*q+i if side else 5*i+q
                bank = x%4
                if not side and c.skew=='auto' and x>=4:
                    bank = (bank+1)%4
                cells.append([lane,bank,data[10*side+x]])
        if 0<wave<5 and c.skew==0:
            spill = cells.pop(1)
            yield [g,wave,0,cells]
            yield [g,wave,1,[spill]]
        else:
            yield [g,wave,0,cells]


def frames(c,lines):
    """Attach a wave to each issue and check it against the eventual return."""
    require(c.shape==(2,5,2) and c.depth==1 and c.skew in (0,'auto'),'wrong replay profile')
    frames = []
    generation = 0
    reads = iter(packets(c,generation))
    slot = None
    events = []
    for event in lines:
        op,*fields = event.split()
        key = fields[:3]
        if op=='end':
            break
        if op in ('tick','reset','tail'):
            require(int(fields[0])==len(frames),'edge gap')
            if op=='reset':
                generation += 1
                reads = iter(packets(c,generation))
                events.append(event)
            frames.append(dict(events=events,slot=slot,g=generation))
            events = []
            continue
        events.append(event)
        if op=='issue':
            require(slot is None,'double allocation')
            slot = [len(frames),key,next(reads)]
        if op in ('take','drop','hold','old'):
            require(slot and key==slot[1],'unknown reply')
            g,_,_,cells = slot[2]
            require((g!=generation)==(op in ('drop','old')),'wrong generation')
            expected = [v for lane,_,value in cells for v in (lane,value)]
            require(expected==list(map(int,fields[3:])),'incorrect bank payload')
            if op in ('take','drop'):
                slot = None
    require(not events and slot is None and generation==2 and next(reads,None) is None,
            'incomplete replay')
    return frames


def render(rows):
    runs = [dict(clocks=cost[0],packets=cost[1],waits=cost[-1],frames=frames(c,lines))
            for c,cost,_,lines in rows]
    first = next(i for i,(a,b) in enumerate(zip(*(r['frames'] for r in runs))) if a!=b)
    require(first==13 and [r['clocks'] for r in runs]==[59,83],'timing changed')
    payload = dict(first=first,runs=runs,product=rows[0][2],jobs=rows[0][0].data)
    template = (ROOT/'examples/operands.html.in').read_text(encoding='utf-8')
    return template.replace('/*CAPTURE*/',json.dumps(payload,separators=(',',':')))


def outputs(binary):
    rows = compare(binary,narrow(read_jobs(FIXTURE)))
    require(rows[0][2]==[81920,0,0,32512],'fixture changed')
    yield '../operands.html',render(rows)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('input',nargs='?',type=Path,default=FIXTURE)
    parser.add_argument('--slow',action='store_true',help='use the one-entry reset example')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--html',action='store_true',help='print a self-contained slow-window replay')
    mode.add_argument('--emit',action='store_true',help='print verified watch inputs')
    mode.add_argument('--check',action='store_true',help='verify the bundled offline demo')
    args = parser.parse_args()
    binary = ROOT/'build/watch'
    if args.check:
        if args.input!=FIXTURE or args.slow:
            parser.error('--check uses only the bundled slow-window fixture')
        for name,body in outputs(binary):
            require((ROOT/'examples'/name).read_bytes()==body.encode(),'stale replay')
            print('Verified',name)
    else:
        try:
            base = read_jobs(args.input)
            rows = compare(binary,narrow(base) if args.slow or args.html else base)
        except (ValueError,OSError) as error:
            parser.error(str(error))
        if args.html:
            sys.stdout.buffer.write(render(rows).encode())
            sys.exit(0)
        for c,cost,values,_ in rows:
            if args.emit:
                print(c.line(),end='')
            else:
                print(f'layout {c.skew}   clocks {cost[0]}   packets {cost[1]}   bytes {cost[2]}')
                n = c.shape[2]
                for start in range(0,len(values),n):
                    print(*values[start:start+n])
