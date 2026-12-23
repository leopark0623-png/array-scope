"""Compare registered grant timing on identical request and return resources."""
import argparse
from collections import Counter
from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.oldest_study import LINKS, ages
from examples.share_study import frames
from examples.queue_study import account, capture, panel, progress, table
from verify.edges import require

MODES = ('direct','serial','overlap')


def audit(c,lines):
    """Recover each selected packet's length from its later original handshake."""
    maxima = ages(c,lines)
    active,packets = {},{}
    t = 0
    beats = {}
    for line in lines:
        op,*fields = line.split()
        key = tuple(fields[:3])
        if op in ('reset','tick','tail'):
            t += 1
        elif op=='select':
            require(t not in packets,'two selections')
            active[key] = t
            packets[t] = None
        elif op=='beat':
            require(t not in beats,'shared beat')
            beats[t] = int(fields[0])
        elif op in ('take','drop'):
            require(key in active,'orphan response')
            packets[active.pop(key)] = (t,(len(fields)-3)//2)
    require(not active,'missing response')
    last = -1
    overlap = 0
    for start,(returned,size) in packets.items():
        require(1<=size<=4 and start>last,'packet collision')
        if c.timing=='serial':
            require(start>last+1,'serial grant during transfer')
        if c.timing=='overlap' and start==last+1:
            overlap += 1
        for offset in range(0,size,c.width):
            last = start+offset//c.width
            require(beats.pop(last,None)==min(size-offset,c.width),'packet byte mismatch')
        require(last<=returned,'premature handshake')
    require(not beats,'unowned data')
    return maxima,overlap


def compare(binary,d,b):
    variants = (replace(c,depth=d,width=b,sharing='greedy',oldest=True,timing=m)
                for c in panel() for m in MODES)
    stream = iter(capture(binary,variants))
    counts = Counter()
    patterns = Counter()
    extremes = {}
    matched = {}
    for base in panel():
        group = []
        for m in MODES:
            c,t,_,lines = next(stream)
            require(c==replace(base,depth=d,width=b,sharing='greedy',oldest=True,timing=m),
                    'different inputs')
            if t is None:
                require(lines[-1]=='unproven','unexpected rejection')
                continue
            account(c,lines)
            age,pairs = audit(c,lines)
            _,_,costs = progress(c,lines)
            require(sum(l.startswith('discard ') for l in lines)==2,'lost copy')
            group.append((c,t,lines[-1].split()[2:],age,pairs,costs))
        admitted = {r[0].timing for r in group}
        patterns[tuple(int(m in admitted) for m in MODES)] += 1
        if d==1:
            require(('serial' in admitted)==('overlap' in admitted),'single-slot admission')
        if len(group)!=3:
            continue
        require(group[0][2]==group[1][2]==group[2][2],'different matrices')
        a,s,o = (r[1] for r in group)
        matched[base] = (a,s,o)
        require(d!=1 or s==o,'single-slot timing')
        counts.update(common=1,direct=a,serial=s,overlap=o,faster=o<s,equal=o==s,
                      slower=o>s,adjacent_starts=group[2][4],faster_than_direct=o<a)
        for case,_,_,age,_,_ in group:
            k = case.timing+'_wait'
            counts[k] = max(counts[k],age['wait'])
        for name,delta in [('saving',s-o),('penalty',o-s)]:
            if delta>0 and (name not in extremes or extremes[name][0]<delta):
                diff = [y-x for x,y in zip(group[1][-1],group[2][-1])]
                require(sum(diff)==o-s,'unexplained delta')
                extremes[name] = delta,a,s,o,*diff,*(g[0].line().strip() for g in group)
    require(next(stream,None) is None and sum(patterns.values())==1188,'bad panel')
    return counts,patterns,extremes,matched


def results(binary):
    rows,admissions,cases = [],[],[]
    fields = ('common direct serial overlap faster equal slower faster_than_direct adjacent_starts '
              'direct_wait serial_wait overlap_wait')
    wide = {}
    for link in sorted((*LINKS,(3,4))):
        counts,patterns,extremes,matched = compare(binary,*link)
        if link[1]==4:
            wide[link[0]] = matched
        rows.append([*link]+[counts[k] for k in fields.split()])
        admissions.extend([*link,*k,v] for k,v in sorted(patterns.items()))
        cases.extend([*link,name,*row] for name,row in extremes.items())
    # Freeze the loss cohort at two entries. Keep rejected controls visible.
    cohort = []
    for base,(_,s,o) in wide[2].items():
        if s>=o:
            continue
        row = [replace(base,sharing='greedy').line().strip()]
        for d in (2,3,4):
            row.extend(wide[d].get(base,('excluded',)*3))
        cohort.append(row)
    yield 'registered_depth.csv',table('stimulus direct2 serial2 overlap2 direct3 serial3 overlap3 '
                                       'direct4 serial4 overlap4',cohort)
    yield 'registered.csv',table('depth width '+fields,rows)
    yield 'registered_admission.csv',table('depth width direct serial overlap jobs',admissions)
    yield 'registered_cases.csv',table('depth width effect clocks direct serial overlap credit '
        'address reuse drain queue direct_input serial_input overlap_input',cases)


def witness(binary):
    base = next(c for c in panel() if c.first==9 and c.delay==37 and
                c.mask=='1010101' and c.shift==0)
    jobs = [replace(base,sharing='greedy',depth=d,width=4,oldest=True,timing=m)
            for d,m in ((2,'serial'),(2,'overlap'),(3,'overlap'))]
    for c,t,_,lines in capture(binary,jobs):
        require(t is not None,'witness rejected')
        audit(c,lines)
        first = progress(c,lines)[0][0]
        live = old = 0
        rows = []
        for edge,events in frames(lines):
            if edge=='reset':
                old,live = old+live,0
            for event in events:
                op = event.split()[0]
                old -= op=='drop'
                live += (op=='issue')-(op=='take')
            require(min(live,old)>=0 and live+old<=c.depth,'bad occupancy')
            rows.append((old,live,'wait queue' in events))
        require(live==old==0,'undrained memory')
        yield c,t,first,rows


def diagram(runs):
    ink,stale,use = '#172f4c','#bd501f','#087575'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 540" role="img">',
           '<title>Queue occupancy after each clock across a consumer reset</title>',
           '<rect width="1080" height="540" rx="14" fill="#f5f8fc"/>',
           '<g font-family="DejaVu Sans,sans-serif" fill="'+ink+'">']

    def label(x,y,value,size=16,bold=False):
        weight = 'bold' if bold else 'normal'
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}">{value}</text>')

    def box(x,y,w,h,color):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{color}"/>')

    def x(t):
        return 230+(t-18)*18

    label(32,44,'How two cancelled reads block the next job',28,True)
    label(32,76,'Entries occupied after each clock   /   4 bytes per clock   /   READY 1010101   /   delay 37')
    for i,(color,name) in enumerate(((stale,'Cancelled'),(use,'Live'),('#cbd8e6','Free'),(ink,'Queue wait'))):
        box(32+i*185,98,17,16,color)
        label(58+i*185,112,name)
    for t in (18,23,28,32,37,42,47,52,57,62):
        label(x(t)-2,157,t,15)
    label(33,157,'Clock',15,True)
    for i,(c,end,first,rows) in enumerate(runs):
        y = 234+i*107
        label(32,y-38,c.timing.capitalize()+' / '+str(c.depth)+' slots',17,True)
        label(32,y-14,f'First collection {first}',15)
        label(32,y+7,f'Publish in {end} clocks',15)
        for t in range(18,64):
            old,live,wait = rows[t]
            for k in range(c.depth):
                color = stale if k<old else use if k<old+live else '#cbd8e6'
                box(x(t),y-21*(k+1),16,18,color)
            if wait:
                box(x(t),y+2,16,6,ink)
    for t in (23,32):
        svg.append(f'<path d="M{x(t)-1} 164v305" stroke="#4e6380" stroke-dasharray="3 4"/>')
    label(32,504,'Reset at 23 cancels in-flight reads. The replacement job first requests space at 32.',17,True)
    return '\n'.join(svg+['</g></svg>',''])


def outputs(binary):
    runs = list(witness(binary))
    require([(t,f) for _,t,f,_ in runs]==[(136,34),(151,62),(136,34)],'witness changed')
    yield 'registered.svg',diagram(runs)
    yield from results(binary)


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
