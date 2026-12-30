"""Compare combinational and registered slot permission for a signed scalar job."""
import argparse
from collections import Counter
from functools import lru_cache
from itertools import combinations, islice
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.double_reset import DEMO, EXE, SIGNED, replay, require, record
from examples.panel_restart import grant

BATCH = ROOT/'build/free-slot'
RULES = ('first','all')


@lru_cache(maxsize=4096)
def launch(mask):
    """Read timing is independent of return occupancy in this workload."""
    def start(cut):
        return grant(4,('10',mask),DEMO,SIGNED,cut)
    a = start(0)
    b = start(a+1)
    return a,b,start(b+1)


def schedule(mask,lag,rule,registered):
    """Event reference for the one-grant job. No C++ observations as inputs."""
    a,b,loaded = launch(mask)
    n = len(mask)
    def ready(t):
        return t+(mask+mask).index('1',t%n)-t%n

    def due(t):
        return t+(lag if (t-a)%64==0 else 1)

    # A transfer on either reset edge is suppressed. A discard on the
    # second grant edge itself is legal and leaves just one cancellation.
    first_drop = ready(max(a+2,due(a)))
    done = []
    old = [(due(b),b)]
    if first_drop<=b:
        done.append((a,first_drop))
    else:
        old.append((due(a),a))
    old.sort()
    cursor = b+2
    release = cursor
    while len(old)>int(rule=='first'):
        arrival,owner = old.pop(0)
        drop = ready(max(cursor,arrival))
        done.append((owner,drop))
        cursor = drop+1
        release = drop+int(registered)
    issued = max(loaded,release)
    # Insert the live request in deadline order, using age for ties.
    for arrival,owner in sorted(old+[(due(issued),issued)]):
        tick = ready(max(cursor,arrival))
        cursor = tick+1
        if owner==issued:
            take = tick
        else:
            done.append((owner,tick))
    # A single store uses 001, then publication uses 01.
    store = take+1+(2-(take+1))%3
    commit = store+1+store%2
    return (release if registered else -1,issued,take,commit,max(commit,done[-1][1]),
            1+int(first_drop>b or done[-1][1]>issued),*done[0],*done[1])


def check_trace(mask,lag,rule,registered,exe):
    """Check the full JSON path against both the vector and scalar schedules."""
    a,b,_ = launch(mask)
    latency = [1]*64
    latency[a%64] = lag
    run = replay(mask,latency,a+1,b+1,rule,exe=exe,registered=registered)
    data = record(run)
    take = next(e['cycle'] for e in run['trace'] if e.get('response',{}).get('ready'))
    row = (run.get('registered_free',{}).get('eligible',-1),data['grant'],take,
           data['commit'],data['quiet'],data['peak'],*data['drops'][0],*data['drops'][1])
    require(row==schedule(mask,lag,rule,registered),(mask,lag,rule,registered,row))
    return row


def masks():
    for period in range(1,65):
        for phase in range(period):
            yield 'single','0'*phase+'1'+'0'*(period-1-phase)
    # All short masks with multiple pulses, including adjacent READY edges.
    for n in range(2,9):
        for bits in range(1,1<<n):
            if bits & (bits-1):
                yield 'multiple',format(bits,f'0{n}b')


def pulse_mask(phases):
    return ''.join('1' if t in phases else '0' for t in range(64))


def workloads():
    for kind,mask in masks():
        for lag in range(1,65):
            yield kind,mask,lag
    for phases in combinations(range(64),3):
        yield 'three',pulse_mask(phases),60


def sweep(exe=BATCH):
    groups = {}
    worst = {}
    inputs = workloads()
    while cases := list(islice(inputs,4096)):
        raw = ''.join(f'{mask} {lag} {launch(mask)[0]} {launch(mask)[1]}\n' for _,mask,lag in cases)
        lines = subprocess.check_output([exe],input=raw,text=True,timeout=120).splitlines()
        require(len(lines)==4*len(cases),'truncated batch')
        rows = iter(lines)
        for kind,mask,lag in cases:
            for rule in RULES:
                key = kind,rule
                counts = groups.setdefault(key,Counter())
                pair = []
                for registered in (False,True):
                    got = tuple(map(int,next(rows).split()))
                    want = schedule(mask,lag,rule,registered)
                    require(got==want,(key,mask,lag,registered,got,want))
                    pair.append(got)
                direct,delayed = pair
                shift = delayed[1]-direct[1]
                change = delayed[3]-direct[3]
                require(shift in (0,1) and (shift or direct[1:]==delayed[1:]),'unstable pair')
                counts['pairs'] += 1
                counts['shifted'] += shift
                counts['later' if change>0 else 'earlier' if change<0 else 'equal'] += 1
                for sign in (-1,1):
                    if sign*change>sign*worst.get((key,sign),(0,))[0]:
                        worst[key,sign] = change,mask,lag,pair
    return groups,worst


def chart():
    """Draw only values checked on the complete C++ JSON path."""
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="576" viewBox="0 0 1080 576">',
             '<title>Equal READY duty, opposite changes in commit time</title>',
             '<desc>Moving three pulses one clock later changes the effect of registering permission from plus 62 to minus 60 clocks.</desc>',
             '<rect width="1080" height="576" fill="#102138"/>',
             '<g font-family="DejaVu Sans, sans-serif" fill="#f5f9ff">']
    add = parts.append
    def label(x,y,value,size=17,colour='#f5f9ff',weight=400,anchor='start'):
        add(f'<text x="{x}" y="{y}" fill="{colour}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{value}</text>')
    dim,fast,slow = '#b6cbe2','#66e3bc','#ffbc73'
    label(40,38,'ARRAYSCOPE    /    RETURN PORT                                      SYNTHETIC   •   FIRST FREE SLOT',15,dim,700)
    label(40,85,'Same duty cycle, opposite timing effects',36,weight=700)
    label(40,119,'A grant at phase 11 waits 60 clocks for memory. Every other phase takes one clock.',20,dim)
    for i,phase in enumerate((10,11)):
        y = 148+184*i
        mask = pulse_mask(range(phase,phase+3))
        rows = [check_trace(mask,60,'first',flag,EXE) for flag in (False,True)]
        delta = rows[1][3]-rows[0][3]
        add(f'<rect x="32" y="{y}" width="1016" height="168" rx="14" fill="#1b324c"/>')
        label(54,y+34,f'READY at {phase}, {phase+1}, {phase+2}   /   64',21,weight=700)
        label(1020,y+34,f'{abs(delta)} clocks {"later" if delta>0 else "earlier"}',21,
              slow if delta>0 else fast,700,'end')
        for x,name in [(250,'GRANT'),(365,'ACCEPT'),(483,'COMMIT')]:
            label(x,y+67,name,14,dim,700,'end')
        for t in (70,90,110,130,145):
            x = 540+6*(t-70)
            label(x,y+67,t,14,dim,anchor='middle')
            add(f'<path d="M{x} {y+76}v76" stroke="#425970"/>')
        for j,(_,g,t,c,*_) in enumerate(rows):
            h = y+94+40*j
            colour = fast if c<100 else slow
            label(54,h+6,['Direct','Registered'][j],18)
            for x,v in [(250,g),(365,t),(483,c)]:
                label(x,h+6,v,19,colour,700,'end')
            start = 540+6*(g-70)
            add(f'<rect x="{start}" y="{h-7}" width="{6*(t-g)}" height="14" fill="{colour}"/>')
            add(f'<rect x="{start+6*(t-g)}" y="{h-7}" width="{6*(c-t)}" height="14" fill="#edf4ff"/>')
    label(40,541,'Clock 70–145   /   Colour shows grant to acceptance. White shows the wait to commit.',17,dim)
    label(40,565,'Both runs reset at 0, 12 and 24. Each publishes the signed result −16,256.',16,dim)
    return '\n'.join(parts+['</g></svg>',''])


def table(groups,worst):
    for (kind,rule),counts in groups.items():
        low,high = (worst.get(((kind,rule),s),(0,))[0] for s in (-1,1))
        values = [counts[k] for k in ('pairs','shifted','earlier','equal','later')]
        yield f'| {kind} | {rule} | ' + ' | '.join(f'{v:,}' for v in values) + f' | {low} to {high} |'


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe',type=Path,default=BATCH,help='batch executable')
    parser.add_argument('--chart-only',action='store_true',help='replay the four JSON examples')
    parser.add_argument('--write-svg',action='store_true',help='regenerate the figure')
    args = parser.parse_args()
    svg = ROOT/'examples/free-slot.svg'
    rendered = chart()
    if args.write_svg:
        svg.write_text(rendered,encoding='utf-8')
    require(svg.read_text(encoding='utf-8')==rendered,'stale timing chart')
    print('Four signed traces and chart matched')
    if not args.chart_only:
        groups,worst = sweep(args.exe)
        rows = '\n'.join(table(groups,worst))
        print(rows)
        require(sum(c['pairs'] for c in groups.values())==409216,'incomplete sweep')
        require(rows in (ROOT/'docs/FREE_SLOT.md').read_text(encoding='utf-8'),'stale sweep table')
