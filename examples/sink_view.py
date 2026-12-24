"""Build a local, dependency-free comparison from checked watch transcripts."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.capacity import HERE, example, ledger, parse, require
from examples.read_delay import capture
from examples.reduce_bursts import conflict, wide
from verify.return_credits import check_returns


def cases(data):
    for key in ('bandwidth','storage'):
        row = data['paths']['queue'][key]['best']
        yield [parse(s) for s in row['lines']],0,row['clocks'],row['idle']
    reset = replace(example(6),sharing='lend',depth=3,first=8,second=9,feedback=1)
    yield [replace(reset,sink=(2,w,'00000001')) for w in (1,2)],None,[66,35],[80,40]
    rev = conflict()
    yield [rev, wide(rev)],0,[195,196],[196,196]
    timed = parse('2 34 1110 0 1 pool double 20 1 11 1 lend_fb1 3 2 extra 3 mesh shift 0 oldest 3 3 shape 2 9 2 0 sink 2 1 010')
    jobs = [replace(timed,sink=(2,w,'010')) for w in (1,2)]
    yield jobs,None,[68,83],[68,83]
    yield jobs,6,[92,83],[92,83]


def reductions(search):
    base = parse(search['reduced']['line'])
    winners = search['reduced']['winners']
    one, two, four = (wide(base,tuple(winners[k]['bursts'])) for k in ('split','issues','pins'))
    yield [base,one],0,[175,176],[176,176]
    yield [wide(base),two],0,[176,176],[176,176]
    yield [wide(base),four],0,[176,176],[176,176]
    yield [base,one],None,[175,172],[176,174]


def export(data, reduced=False):
    pairs = []
    for jobs,slow,clocks,idle in (reductions(data) if reduced else cases(data)):
        pair = []
        for i,job in enumerate(jobs):
            lines,raw = capture(job,False,slow)
            ledger(job,lines)
            stats = check_returns(job,lines)
            frames,events = [],[]
            for line in lines[:-1]:
                op = line.split()[0]
                if op in ('tick','tail','reset'):
                    fields = events.pop().split()
                    require(fields[0]=='balance','missing balance')
                    frames.append([op,*map(int,fields[1:]),events])
                    events = []
                else:
                    events.append(line)
            _,end,*product = lines[-1].split()
            require(int(end)==clocks[i] and len(frames)==idle[i],'witness changed')
            args = '--sideband' + ('' if slow is None else f' --slow-read {slow}')
            command = f"echo '{job.line().strip()}' | build/watch {args}"
            pair.append(dict(frames=frames,result=int(end),product=product,sink=job.sink,
                             ready=job.mask,command=command,maxAge=stats['max_age']))
            if reduced:
                require((job.first,job.second,job.tags)==(0,1,2),'unexpected reset prefix')
                codes = [(1<<job.bits)+((job.extra>>k)&1) for k in range(4)]
                pair[-1].update(bursts=job.bursts,pins=raw[1:],codes=codes,lifetime=job.lifetime)
        require(pair[0]['product']==pair[1]['product'],'product changed')
        pairs.append(pair)
    if reduced:
        return 'runs.push(...'+json.dumps(pairs,separators=(',',':'))+');\n'
    return 'const runs = '+json.dumps(pairs,separators=(',',':'))+';\n'


def chart(data):
    rows = data['paths']['queue']
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 460" role="img" aria-labelledby="title">',
           '<title id="title">Return storage versus service width in the direct queue</title>',
           '<rect width="920" height="460" rx="18" fill="#0a1d2d"/>',
           '<g font-family="DejaVu Sans,sans-serif" fill="#f1f6fa">']
    mint,amber,muted = '#67e1c2','#ffbc77','#b1c9da'

    def label(x,y,s,size=17,color='#f1f6fa',weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{s}</text>')

    label(36,51,'How fast can the issuer recover its credits?',31,weight=700)
    label(36,85,'3,072 matched cases   /   Three read entries   /   One service opportunity every four clocks',17,muted)
    label(36,141,'Pending limit × width',16,muted)
    label(268,141,'Total clocks to result',16,mint)
    label(645,141,'To idle',16,amber)
    label(773,141,'Max age',16,muted)
    for i,key in enumerate(('1x1','2x1','2x2')):
        row = rows[key]
        y = 184+63*i
        label(36,y,key.replace('x','   ×   '),21,weight=700)
        for j,color in [('edges',amber),('clocks',mint)]:
            svg.append(f'<rect x="222" y="{y-15}" width="{row[j]/1100:.2f}" height="16" fill="{color}"/>')
        label(540,y,f"{row['clocks']:,}",19,mint)
        label(645,y,f"{row['edges']:,}",19,amber)
        label(773,y,str(row['max_age'])+' clocks',18)
    gain = 1-rows['2x2']['clocks']/rows['2x1']['clocks']
    label(36,377,f'At limit two, doubling return width cut result clocks by {gain:.2%}.',21,mint,700)
    label(36,418,'Bars start at zero. Amber marks the drain after publication. Synthetic C++ simulation.',16,muted)
    return '\n'.join(svg+['</g></svg>',''])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    data = json.loads((HERE/'credit_sink.json').read_text())
    search = json.loads((HERE/'burst_search.json').read_text())
    for name,content in [('sink_cases.js',export(data)),('credit_sink.svg',chart(data)),
                         ('burst_cases.js',export(search,True))]:
        if args.check:
            require((HERE/name).read_text()==content,'stale '+name)
        else:
            (HERE/name).write_text(content)
