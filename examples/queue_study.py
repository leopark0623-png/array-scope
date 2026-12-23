"""Paired memory-link experiments. Only compare timings on common admissions."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.collection_study import capture, prefix, progress, sources, table
from examples.guarantee_study import Case, stall_cap
from verify.edges import require

LINKS = ((0,0),(1,4),(2,4),(4,4),(2,2),(2,1))
SHIFTS = range(-4,5)


def panel():
    masks = {'1111111'}
    for word in ('1111011','1111000','1010101'):
        masks.update(word[i:]+word[:i] for i in range(7))
    for mask,delay,(a,b),shift in product(sorted(masks),(5,13,37),((9,23),(12,24)),SHIFTS):
        yield Case(2,delay,mask,a,b,'pool','double',20,1,11,1,stall_cap(mask),2,
                   True,extra=9,mesh=True,shift=shift)


def variants(case):
    for depth,width in LINKS:
        for policy in ('','greedy'):
            yield replace(case,depth=depth,width=width,sharing=policy)


def account(c,lines):
    """Check packet conservation independently of the schedule predictor."""
    outstanding = sent = received = peak = 0
    for line in lines:
        fields = line.split()
        if fields[0]=='beat':
            n,occupied = map(int,fields[1:])
            require(0<n<=c.width and occupied==outstanding,'bad serialization')
            sent += n
        if fields[0] in ('take','drop'):
            outstanding -= 1
            received += (len(fields)-4)//2
            require(outstanding>=0 and (not c.depth or received<=sent),'early return')
        if fields[0]=='issue':
            outstanding += 1
            peak = max(peak,outstanding)
        if line=='wait queue':
            require(outstanding==c.depth and c.depth,'spurious queue wait')
    require(not outstanding and (not c.depth or (peak<=c.depth and sent==received)),
            'unbalanced memory queue')
    return peak


def study(binary):
    totals = {link:Counter() for link in LINKS}
    phases = {(link,s):Counter() for link in LINKS for s in SHIFTS}
    wider = Counter()
    worst = {}
    runs = iter(capture(binary,(v for c in panel() for v in variants(c))))
    for base in panel():
        group = {}
        for link in LINKS:
            r,g = next(runs),next(runs)
            c,a,_,x = r
            d,b,_,y = g
            require(c==replace(base,depth=link[0],width=link[1]) and
                    d==replace(c,sharing='greedy') and sources(x)==sources(y),'pair drift')
            if a is None:
                require(x[-1]==y[-1]=='unproven','admission changed')
                totals[link]['rejected'] += 1
                continue
            require(b is not None and x[-1].split()[2:]==y[-1].split()[2:],'product mismatch')
            for case,lines in ((c,x),(d,y)):
                _,_,costs = progress(case,lines)
                fixed = 16+35+1+9+1
                require(sum(costs)+fixed+case.second+1==int(lines[-1].split()[1]),
                        'unclassified wait')
                account(case,lines)
                require(sum(l.startswith('discard ') for l in lines)==2,'lost copy')
            group[link] = (a,b,prefix(x),prefix(y),y.count('wait queue'),d)
        if len(group)!=len(LINKS):
            continue
        for link,(a,b,u,v,q,d) in group.items():
            for stats in (totals[link],phases[link,base.shift]):
                stats.update(common=1,reserve=a,greedy=b,win=b<a,tie=b==a,loss=b>a,
                             equal_loss=b>a and u==v,queue_wait=q)
        for label,src,dst in [('depth1to2',(1,4),(2,4)),('depth2to4',(2,4),(4,4)),
                              ('width1to2',(2,1),(2,2)),('width2to4',(2,2),(2,4))]:
            a,b = group[src],group[dst]
            diff = b[1]-a[1]
            wider[label,'loss' if diff>0 else 'win' if diff<0 else 'tie'] += 1
            if label not in worst or worst[label][0]<diff:
                worst[label] = (diff,a[1],b[1],a[-1].line().strip(),b[-1].line().strip())
    require(next(runs,None) is None,'extra cases')
    require(totals[0,0]['common']>0,'no common cases')
    return totals,phases,[(k,wider[k,'win'],wider[k,'tie'],wider[k,'loss'],*v) for k,v in worst.items()]


def sweep(binary):
    # Freeze the two-width regression, then move only the second window.
    seed = Case(2,37,'1010110',9,23,'pool','double',20,1,11,1,3,2,True,
                'greedy',9,mesh=True,depth=2,width=2)
    cases = (replace(seed,shift=s,width=w) for s in SHIFTS for w in (2,4))
    for c,t,_,lines in capture(binary,cases):
        if t is None:
            require(lines[-1]=='unproven','unexpected rejection')
            yield [20+c.shift,c.width,'unproven','','']
        else:
            account(c,lines)
            yield [20+c.shift,c.width,t,lines.count('wait queue'),progress(c,lines)[0][0]]


def figure(rows):
    data = {(w,b):t for w,b,t,_,_ in rows}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 478" role="img">',
           '<title>Two link widths at nine slow-window positions</title>',
           '<rect width="940" height="478" fill="#edf3f5"/>',
           '<g font-family="DejaVu Sans,sans-serif">']
    def label(x,y,s,size=15,color='#15364b',anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}">{s}</text>')
    label(30,40,'A wider link costs 22 clocks when the slow window starts at 21',24)
    label(30,70,'Same 2-entry FIFO, input matrices, resets and READY signal. Shorter bars finish sooner.',16)
    colors = {2:'#006f69',4:'#ae481c'}
    for b,x in ((2,30),(4,235)):
        svg.append(f'<rect x="{x}" y="91" width="16" height="16" fill="{colors[b]}"/>')
        label(x+24,105,f'{b} bytes per clock')
    label(455,105,'—   Copy timing cannot be guaranteed')
    svg.append('<rect x="24" y="125" width="892" height="275" fill="white" rx="8"/>')
    svg.append('<rect x="546" y="132" width="86" height="262" fill="#fff0d8" rx="6"/>')
    for n in (0,50,100):
        y = 359-n*1.3
        label(68,y+5,n,14,anchor='end')
        svg.append(f'<path d="M78 {y}h818" stroke="#bfced7"/>')
    for w in range(16,25):
        x = 124+93*(w-16)
        label(x,385,w,16,anchor='middle')
        for b,offset in ((2,-18),(4,18)):
            value = data[w,b]
            if value=='unproven':
                label(x+offset,343,'—',16,colors[b],'middle')
                continue
            h = value*1.3
            svg.append(f'<rect x="{x+offset-15}" y="{359-h}" width="30" height="{h}" fill="{colors[b]}"/>')
            label(x+offset,352-h,value,14,colors[b],'middle')
    label(30,431,'Horizontal axis: first issue clock of the second slow window. Vertical axis: clocks to publication.')
    label(30,457,'Synthetic 2 × 2 mesh  /  Greedy  /  delay 37  /  resets at 9 and 23  /  READY 1010110',14)
    return '\n'.join(svg+['</g></svg>',''])


def outputs(binary):
    rows = list(sweep(binary))
    yield 'queue_window.csv',table('window width publish queue_wait first_collection',rows)
    yield 'queue.svg',figure(rows)
    totals,phases,witnesses = study(binary)
    fields = 'common reserve greedy win tie loss equal_loss queue_wait'
    yield 'queue.csv',table('depth width rejected '+fields,
        [[*k,r['rejected']]+[r[f] for f in fields.split()] for k,r in totals.items()])
    yield 'queue_phase.csv',table('depth width shift '+fields,
        [[*k,s]+[r[f] for f in fields.split()] for (k,s),r in phases.items()])
    yield 'queue_changes.csv',table('change win tie loss worst before after input_before input_after',witnesses)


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
