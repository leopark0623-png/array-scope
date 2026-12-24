"""Replay identical reset schedules against three descriptor issue policies."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys
import json

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from examples.fetch import case
from examples.reshape import checked_bounds


def compare(ack,read,delays,edges,detail=False):
    args,options = case(resets=edges,fetch=None,ack=ack)
    args = (*args[:4],(read,'1','1'))
    runs = []
    logs = []
    for count,defer in ((1,False),(2,False),(2,True)):
        job,r = checked_bounds(args,dict(options,tags=(count,*delays),defer=defer))
        if job['commit'][0]!=len(edges) or job['c']!=([-16256] if edges else [31,36]):
            raise ValueError(('incomparable publication',ack,read,delays,edges))
        runs.append((r.observed,job['descriptor_bytes'],job['stale_fetch']))
        if detail:
            log = []
            for t,e in enumerate(job['events']):
                if e[0]=='G':
                    if e[4]:
                        log.append([t,'Issue',e[1],e[3],e[2]])
                    if e[6]:
                        log.append([t,'Install' if e[7]==e[1] else 'Discard',e[7],e[5],e[8]])
                elif e[0] in ('X','I','V'):
                    log.append([t,dict(X='Reset',I='Activate',V='Publish')[e[0]]])
            logs.append([*runs[-1],log])
    if not edges and runs[1]!=runs[2]:
        raise ValueError(('uninterrupted regression',ack,read,delays,runs))
    return logs if detail else runs


def grid():
    # Additional calendars outside the single-grant, always-ready replay.
    for p in (5,7,11,13,17,19):
        for f in range(p):
            ack = ''.join('1' if i in (f,(f+p//3)%p) else '0' for i in range(p))
            for delays in ((6,3),(2,9),(5,5)):
                yield ack,'10110',delays


def sweep():
    for edges in ((),(2,),(6,),(10,),(2,6,10)):
        rows = [(cfg,compare(*cfg,edges)) for cfg in grid()]
        print('X',edges,'cases',len(rows),'requested bytes',
              [sum(r[i][1] for _,r in rows) for i in range(3)])
        for i,label in enumerate(('one','eager')):
            diff = [r[2][0]-r[i][0] for _,r in rows]
            print(label,'faster/equal/slower',sum(x<0 for x in diff),diff.count(0),
                  sum(x>0 for x in diff),'range',min(diff),max(diff),
                  'worst',rows[diff.index(max(diff))])


def demo():
    return [compare('0'*(p-1)+'1','1',(4,4),(2,)) for p in range(1,9)]


def captures():
    traces = {}
    for second in [0,*range(7,37)]:
        edges = (6,second) if second else (6,)
        traces[second] = compare('00001','101',(12,12),edges,detail=True)
    return traces


def chart(traces):
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="470" viewBox="0 0 960 470" role="img" aria-labelledby="title desc">
<title id="title">A second reset reverses the benefit of deferring a read</title>
<desc id="desc">One reset saves five clocks with deferred reads. With a second reset the same policy loses four clocks against eager issue.</desc>
<rect width="960" height="470" rx="16" fill="#102036"/>
<g font-family="DejaVu Sans, sans-serif" fill="#f5f8ff">
<text x="35" y="48" font-size="26" font-weight="bold">A second reset reverses the timing gain</text>
<text x="35" y="82" font-size="16" fill="#c0cee2">Clocks after the last reset through publication   /   Shorter bars mean faster recovery</text>''']
    for y,second in [(130,0),(285,10)]:
        title = 'Reset at 6 and 10' if second else 'Reset at 6'
        svg.append(f'<text x="35" y="{y}" font-size="18" font-weight="bold">{title}</text>')
        for i,(label,color) in enumerate([('One tag','#9eafc8'),('Two tags, eager','#96baff'),('Two tags, deferred','#60e2c3')]):
            value = traces[second][i][0]
            top = y+13+35*i
            svg.append(f'<text x="35" y="{top+18}" font-size="16">{label}</text>')
            svg.append(f'<rect x="220" y="{top}" width="{value*14}" height="24" rx="4" fill="{color}"/>')
            svg.append(f'<text x="{232+value*14}" y="{top+18}" font-size="17" font-weight="bold">{value}</text>')
    svg.append('''<text x="35" y="444" fill="#c0cee2" font-size="15">Synthetic C++ traces   /   Read mask 101   /   Return mask 00001   /   Both read latencies are 12 clocks</text>
</g></svg>''')
    return '\n'.join(svg)+'\n'


def check_files(refresh):
    traces = captures()
    page = Path(__file__).resolve().parents[1]/'defer.html'
    svg = Path(__file__).with_suffix('.svg')
    marker = '<script id="data" type="application/json">'
    head,body = page.read_text(encoding='utf8').split(marker)
    old,tail = body.split('</script>',1)
    data = json.dumps(traces,separators=(',',':'))
    if refresh:
        page.write_text(head+marker+data+'</script>'+tail,encoding='utf8')
        svg.write_text(chart(traces),encoding='utf8')
    elif old!=data or svg.read_text(encoding='utf8')!=chart(traces):
        raise ValueError('deferred issue captures or chart changed')


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--sweep',action='store_true')
    parser.add_argument('--refresh',action='store_true')
    args = parser.parse_args()
    check_files(args.refresh)
    for p,row in enumerate(demo(),1):
        print(p,row)
    if args.sweep:
        sweep()
