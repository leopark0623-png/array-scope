"""Compare A-bank permutations at fixed logical matrix shapes."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.queue_study import Case, account, capture, progress, table
from examples.registered_study import audit
from verify.edges import require

BASE = Case(2,2,'1',0,1,'pool','double',20,1,11,1,0,2,True,'greedy',9,
            mesh=True,depth=2,width=4,oldest=True,timing='overlap')
LAYOUTS = (0,1,2,3,'auto')


def tiles(c):
    """Closed-form counts from the two operand strides, independent of lane data."""
    m,k,n = c.shape
    for i in range(0,m,2):
        columns = range(0,n,2)
        for j in (columns if i%4==0 else reversed(columns)):
            h,w = min(m-i,2),min(n-j,2)
            # A addresses q and q+K-1 meet on each interior diagonal.
            # B addresses differ by one on full columns and never collide.
            splits = 0
            if h==2 and c.skew!='auto':
                for q in range(1,k):
                    delta = k-1+c.skew*((q+k-1)//4-q//4)
                    splits += delta%4==0
            yield h,w,k+max(h,w)-1,splits,k*(h+w)


def observed_tiles(c,lines):
    """A tile ends when all issues collect and no further issue is attempted."""
    issued = collected = payload = 0
    waiting = done = False
    for line in lines[lines.index(f'reset {c.second}')+1:]:
        if line.startswith('issue '):
            issued += 1
        elif line.startswith('take '):
            payload += (len(line.split())-4)//2
        elif line.startswith('collect '):
            collected += 1
            done = True
        elif line.startswith('wait '):
            waiting = True
        elif line.startswith(('tick ','tail ')):
            if done and not waiting and issued==collected:
                yield collected,payload
                issued = collected = payload = 0
            waiting = done = False
    require(issued==collected==payload==0,'partial tile')


def measure(c,t,lines):
    account(c,lines)
    if c.oldest:  # Only the oldest-ready modes emit explicit selection events.
        audit(c,lines)
    _,_,costs = progress(c,lines)
    m,k,n = c.shape
    # Sum rank-one updates using signed eight-bit wrap at the input.
    values = [0]*(m*n)
    for q in range(k):
        for index in range(m*n):
            i,j = divmod(index,n)
            if c.data:
                a = c.data[2][i*k+q]
                b = c.data[2][m*k+q*n+j]
            else:
                a = ((37*q+53*i+2)&255)-128
                b = 127-((19*q+61*j+2)&255)
            values[index] += a*b
    require(list(map(int,lines[-1].split()[2:]))==values,'outer product mismatch')
    counts = list(tiles(c))
    observed = list(observed_tiles(c,lines))
    require(observed==[(waves+extra,size) for _,_,waves,extra,size in counts],
            'per-tile traffic mismatch')
    packets = sum(x for x,_ in observed)
    payload = sum(y for _,y in observed)
    splits = sum(row[3] for row in counts)
    require(sum(l.startswith('discard ') for l in lines)==2,'copy count')
    return t,packets,payload,splits,*costs


def sweep(binary):
    shapes = list(product(range(1,7),range(2,33),range(1,7)))
    jobs = (replace(BASE,shape=shape,skew=s) for shape in shapes for s in LAYOUTS)
    stream = iter(capture(binary,jobs))
    stats = {k:Counter() for k in range(2,33)}
    for shape in shapes:
        group = []
        for s in LAYOUTS:
            c,t,_,lines = next(stream)
            require(c==replace(BASE,shape=shape,skew=s) and t is not None,'incomplete panel')
            group.append(measure(c,t,lines))
        _,k,_ = shape
        a,b = group[0],group[-1]
        require(b[3]==0 and a[2]==b[2],'mapping changed traffic')
        require(a[3] or a==b,'unexpected change without a conflict')
        stats[k].update(jobs=1,plain=a[0],auto=b[0],saved_packets=a[3],
                        win=b[0]<a[0],tie=b[0]==a[0],loss=b[0]>a[0],
                        linear_best=min(row[3] for row in group[:-1]))
        for s,row in zip(LAYOUTS,group):
            stats[k]['clocks_'+str(s)] += row[0]
    require(next(stream,None) is None,'extra traces')
    return stats


def controls(binary):
    # Keep the single-entry counterexample separate from the sweep.
    narrow = replace(BASE,shape=(2,5,2),depth=1,width=2,first=4,second=20,
                     mask='0111111',stalls=1,shift=-1,delay=37)
    jobs = [replace(BASE,shape=(5,17,5),width=b,skew=s) for b,s in product(range(1,5),LAYOUTS)]
    jobs.extend([narrow,replace(narrow,skew='auto')])
    for c,t,_,lines in capture(binary,jobs):
        require(t is not None,'control rejected')
        yield [c.line().strip(),*measure(c,t,lines)]


def chart(stats):
    """All 36 row/column pairs contribute at each reduction length."""
    ink,red,teal = '#183552','#ac501a','#00766c'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 510" role="img">',
           '<title>Publication clocks by reduction length for 36 matrix shapes per group</title>',
           '<rect width="1000" height="510" rx="16" fill="#f3f7fb"/>',
           '<g font-family="DejaVu Sans,sans-serif" fill="'+ink+'">']

    def label(x,y,s,size=16,bold=False,anchor='start',color=ink):
        weight = 'bold' if bold else 'normal'
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{s}</text>')

    label(34,44,'Where a row stride costs an extra bank read',27,True)
    label(34,77,'Total clocks for 36 shapes per K   /   2 × 2 mesh   /   two queue entries   /   4 bytes per clock')
    for x,name,color in ((40,'Plain',red),(202,'Adaptive',teal)):
        svg.append(f'<rect x="{x}" y="100" width="20" height="16" rx="2" fill="{color}"/>')
        label(x+30,114,name,17,True,color=color)
    label(952,114,'Fewer clocks is better',15,anchor='end')
    for value in range(0,20001,5000):
        y = 405-value/80
        label(92,y+5,f'{value:,}',14,anchor='end')
        svg.append(f'<path d="M103 {y}H965" stroke="#c6d5e1"/>')
    different = [k for k in stats if stats[k]['saved_packets']]
    for i,k in enumerate(different):
        x = 164+i*123
        for field,dx,color in (('plain',-26,red),('auto',26,teal)):
            count = stats[k][field]
            h = count/80
            svg.append(f'<rect x="{x+dx-20}" y="{405-h}" width="40" height="{h}" rx="3" fill="{color}"/>')
            label(x+dx,398-h,count,14,True,'middle',color)
        label(x,434,f'K = {k}',16,True,'middle')
    label(34,479,'Only lengths with a collision are shown. The other 24 lengths produced identical totals.',16)
    return '\n'.join(svg+['</g></svg>',''])


def outputs(binary):
    rows = list(controls(binary))
    require([r[1] for r in rows[-2:]]==[59,83],'counterexample changed')
    yield 'shape_controls.csv',table('input clocks packets bytes splits credit address reuse drain queue',rows)
    stats = sweep(binary)
    fields = 'jobs clocks_0 clocks_1 clocks_2 clocks_3 clocks_auto saved_packets linear_best win tie loss'
    yield 'shape.csv',table('K '+fields,[[k]+[v[f] for f in fields.split()] for k,v in stats.items()])
    yield 'shape.svg',chart(stats)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    for name,data in outputs(ROOT/'build/watch'):
        path = ROOT/'examples'/name
        if args.check:
            require(path.read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            path.write_bytes(data.encode())
