"""Isolate memory service order, fixing the return policy and link resources."""
import argparse
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.queue_study import account, capture, panel, progress, table
from verify.edges import require

LINKS = ((1,4),(2,1),(2,2),(2,4),(4,1),(4,2),(4,4))


def ages(c,lines):
    """Use only observed IDs between issue and original handshake, including drain."""
    pending = {}
    started = set()
    maxima = Counter()
    t = 0
    registered = c.timing!='direct'
    grants = {}
    beats = (4+c.width-1)//c.width
    bound = registered+(c.depth-1)*(beats+(c.timing=='serial'))
    for line in lines:
        op,*fields = line.split()
        key = tuple(fields[:3])
        if op in ('tick','tail','reset'):
            require(int(fields[0])==t,'clock gap')
            t += 1
        elif op=='issue':
            require(key not in pending,'ID still in flight')
            ready = t+1
            for window in (9,20+c.shift):
                if window<=t<=window+1:
                    ready = window+c.delay
            pending[key] = t,ready
        elif op=='grant':
            require(registered and key in pending and key not in started and not grants.get(t+1),
                    'invalid grant')
            require(pending[key][1]<=t,'grant before ready')
            grants[t+1] = key
        elif op=='select':
            if registered:
                require(grants.pop(t,None)==key,'wrong registered packet')
            require(c.oldest and key in pending and key not in started,'bad selection')
            wait = t-pending[key][1]
            require(0<=wait<=bound,'service bound')
            maxima['wait'] = max(maxima['wait'],wait)
            started.add(key)
        elif op in ('take','drop'):
            require(key in pending and (not c.oldest or key in started),'unknown return')
            issued,_ = pending.pop(key)
            started.discard(key)
            stale = any(issued<edge<t for edge in (c.first,c.second))
            require(stale==(op=='drop'),'wrong generation')
            maxima[op] = max(maxima[op],t-issued)
    require(not grants,'lost grant')
    require(not pending and lines[-1].startswith('end '),'incomplete capture')
    return maxima


def compare(binary,link):
    d,b = link
    jobs = (replace(c,sharing='greedy',depth=d,width=b,oldest=order)
            for c in panel() for order in (False,True))
    runs = iter(capture(binary,jobs))
    stats = Counter()
    extremes = {}
    for c,a,_,x in runs:
        other,z,_,y = next(runs)
        require(other==replace(c,oldest=True),'unpaired cases')
        for case,t,lines in ((c,a,x),(other,z,y)):
            if t is None:
                require(lines[-1]=='unproven','unexpected rejection')
            else:
                account(case,lines)
                progress(case,lines)
                require(sum(l.startswith('discard ') for l in lines)==2,'lost copy')
        if d==1:
            require(x==[l for l in y if not l.startswith('select ')],'depth-one mismatch')
        if a is None or z is None:
            stats['fifo_only' if a else 'oldest_only' if z else 'neither'] += 1
            continue
        require(x[-1].split()[2:]==y[-1].split()[2:],'different products')
        stats.update(both=1,fifo=a,oldest=z,faster=z<a,equal=z==a,slower=z>a)
        for name,case,lines in (('fifo',c,x),('oldest',other,y)):
            for op,value in ages(case,lines).items():
                stats[name+'_'+op] = max(stats[name+'_'+op],value)
        for label,sign in (('saving',1),('penalty',-1)):
            change = (a-z)*sign
            if change>0 and (label not in extremes or change>extremes[label][0]):
                extremes[label] = change,a,z,c.line().strip(),other.line().strip()
    require(sum(stats[k] for k in ('both','fifo_only','oldest_only','neither'))==1188,
            'incomplete panel')
    return stats,extremes


def results(binary):
    fields = ('both fifo_only oldest_only neither fifo oldest faster equal slower '
              'fifo_take fifo_drop oldest_take oldest_drop oldest_wait')
    rows,examples = [],[]
    for link in LINKS:
        stats,extremes = compare(binary,link)
        rows.append([*link]+[stats[k] for k in fields.split()])
        examples.extend([*link,label,*row] for label,row in extremes.items())
    yield 'oldest.csv',table('depth width '+fields,rows)
    yield 'oldest_cases.csv',table('depth width effect clocks fifo oldest fifo_input oldest_input',examples)


def replay(binary):
    from examples.share_study import frames
    seed = next(c for c in panel() if c.mask=='1010110' and c.delay==37
                and c.first==9 and c.shift==1)
    sample = []
    for c,expected in ((replace(seed,depth=2,width=4),(142,121)),
                       (replace(seed,depth=2,width=2,mask='0111100',delay=13),(127,132))):
        pair = []
        cases = [replace(c,sharing='greedy',oldest=flag) for flag in (False,True)]
        for case,t,_,lines in capture(binary,cases):
            collected,_,costs = progress(case,lines)
            pair.append(dict(command=case.line().strip(),end=t,clocks=frames(lines),
                             collected=collected,costs=costs,age=ages(case,lines),
                             result=lines[-1].split()[2:]))
        require(tuple(run['end'] for run in pair)==expected and
                pair[0]['result']==pair[1]['result'],'witness drift')
        sample.append(pair)
    return sample


def chart(pair):
    """Cumulative final-job collections. The rightmost tick is elapsed time."""
    end = max(run['end'] for run in pair)
    def x(t):
        return round(90+820*t/end,2)

    def y(n):
        return 270-n*5

    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 326" role="img">',
           '<title>Packets collected after the second reset, by elapsed clocks</title>',
           '<rect width="960" height="326" rx="12" fill="#f2f6fa"/>',
           '<g font-family="DejaVu Sans,sans-serif" font-size="16" fill="#30465d">',
           '<text x="32" y="38" font-weight="bold">Packets collected</text>',
           '<text x="32" y="64">Final job only</text>']
    for n in (0,9,18,26,35):
        svg.append(f'<path d="M90 {y(n)}h820" stroke="#c9d6df"/>')
        svg.append(f'<text x="68" y="{y(n)+5}" text-anchor="end">{n}</text>')
    for t in range(0,end-14,20):
        svg.append(f'<text x="{x(t)}" y="300" text-anchor="middle">{t}</text>')
    svg.append('<text x="927" y="300" text-anchor="end">clocks</text>')
    for i,(name,color,run) in enumerate(zip(('FIFO','Oldest ready'),('#ae4714','#006b70'),pair)):
        path = 'M90 270'+''.join(f' H{x(t+1)} V{y(n)}' for n,t in enumerate(run['collected'],1))
        dash = ' stroke-dasharray="7 4"' if i else ''
        svg.extend([f'<path d="{path} H{x(run["end"])}" fill="none" stroke="{color}" stroke-width="3.5"{dash}/>',
                    f'<circle cx="{x(run["end"])}" cy="95" r="6" fill="{color}"/>',
                    f'<path d="M{345+260*i} 39h38" stroke="{color}" stroke-width="4"{dash}/>',
                    f'<text x="{392+260*i}" y="45" fill="{color}" font-weight="bold">{name} · {run["end"]} clocks</text>'])
    return ''.join(svg+['</g></svg>','\n'])


def outputs(binary):
    sample = replay(binary)
    yield 'oldest.svg',chart(sample[0])
    template = (ROOT/'examples/oldest.html.in').read_text()
    data = json.dumps([dict(plot=chart(pair),runs=pair) for pair in sample],separators=(',',':'))
    yield '../oldest.html',template.replace('/*CASES*/',data)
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
