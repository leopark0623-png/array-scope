"""Regenerate the return-channel witnesses and the summary figure."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.capacity import HERE, example, parse, require
from examples.elastic_view import trace
from verify.return_credits import check_returns


def export(data):
    cases = []
    for key,side in [('queue1','worst'),('stage2','best')]:
        r = data['results'][key][side]
        cases.append((parse(r['lines'][0]),r['packed'],0,r['clocks']))
    cases.extend([
        (replace(example(6),mask='10',stalls=3,second=8,sharing='lend_buf'),True,1,None),
        (replace(example(),depth=4,delay=60,oldest=True,first=6,second=11,
                 sharing='lend'),False,None,[19,19])])
    runs = []
    for base,packed,slow,expected in cases:
        jobs = [replace(base,feedback=i) for i in (0,1)]
        pair = [trace(c,packed,slow) for c in jobs]
        for job,run in zip(jobs,pair,strict=True):
            events = []
            for t,(kind,_,lines) in enumerate(run['rows']):
                events.extend(lines)
                events.append(f'{kind} {t}')
            events.append('end '+str(run['end'])+' '+' '.join(run['out']))
            check_returns(job,events)
        require(not expected or [r['end'] for r in pair]==expected,'witness timing')
        require(pair[0]['out']==pair[1]['out'],'witness products differ')
        args = '--packed' if packed else '--sideband'
        if slow is not None:
            args += f' --slow-read {slow}'
        runs.append(dict(lines=[j.line().strip() for j in jobs],args=args,pair=pair,
                         labels=['Same edge','Registered · +1'],depth=base.depth))
    return 'captures.push(...'+json.dumps(runs,separators=(',',':'))+');\n'


def chart(data):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 414" role="img" aria-labelledby="title">',
           '<title id="title">Simulated publication clocks by queue depth and return latency</title>',
           '<rect width="920" height="414" rx="16" fill="#0e1e32"/>',
           '<g font-family="DejaVu Sans,sans-serif" fill="#eff6ff">']
    mint,amber,muted = '#84e7ce','#ffbe78','#bdd1e5'

    def label(x,y,msg,size=17,color='#eff6ff',weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{msg}</text>')

    label(34,49,'What does one extra clock on credit return cost?',29,weight=700)
    label(34,82,'768 matched simulations per depth   /   Direct queue   /   Total clocks to result',17,muted)
    label(34,133,'Entries',16,muted)
    label(144,133,'Same edge',16,mint,700)
    label(289,133,'Registered',16,amber,700)
    label(448,133,'Extra clocks with registered feedback',16,muted)
    for d in range(1,5):
        result = data['results']['queue'+str(d)]
        a,b = (result[k]['clocks'] for k in ('immediate','registered'))
        y = 178+48*(d-1)
        label(54,y,d,21,weight=700)
        label(144,y,f'{a:,}',21,mint)
        label(289,y,f'{b:,}',21,amber)
        label(448,y,f'{b-a:+,}' if b!=a else '0',20)
        for width,color in [(210,'#2b415b'),(210*(b-a)/13000,amber)]:
            svg.append(f'<rect x="550" y="{y-14}" width="{width:.3f}" height="13" rx="2" fill="{color}"/>')
        label(785,y,f'{(b/a-1):.2%}',20,weight=700)
    label(34,383,'One delayed return can shift multiple handshakes. Clock frequency and silicon area are unmeasured.',15,muted)
    return '\n'.join(svg+['</g></svg>',''])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    data = json.loads((HERE/'return_credits.json').read_text())
    for name,text in [('return_cases.js',export(data)),('return_credits.svg',chart(data))]:
        if args.check:
            require((HERE/name).read_text()==text,'stale '+name)
        else:
            (HERE/name).write_text(text)
