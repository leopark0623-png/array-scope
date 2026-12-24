"""Generate compact paired traces for the offline descriptor timing lab."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.reshape import checked_bounds


def pair(edge, phase, read):
    # Keep the old job busy until X, even for the latest selectable edge.
    ready = '0'*phase+'1'+'0'*(7-phase)
    args = ([[2,3]],[[5],[7]],2,12,(read,'1','1'))
    opts = dict(reset=(edge,),posted=('address',1,(1,),'1'),
                replace=('overlap',ready,[([[-128]],[[127]])],[1]))
    for explicit in (False,True):
        job,result = checked_bounds(args,dict(opts,descriptor=explicit))
        if job['c']!=[-16256] or job['commit'][0]!=1 or result.phase!=result.observed:
            raise ValueError((job,result))
        codes = ''.join(e[0] if e[4] else e[0].lower() for e in job['events'])
        yield [codes,result.phase,job.get('aborted_bytes',0)]


def captures():
    return {f'{edge}-{phase}-{read}':list(pair(edge,phase,read))
            for edge,phase,read in product(range(4),range(8),('1','001'))}


def figure(rows):
    """Plot the two traces using exactly one square per non-reset edge."""
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="450" viewBox="0 0 960 450" role="img" aria-labelledby="title desc">
<title id="title">Three setup clocks can cost a full receiver period</title>
<desc id="desc">After reset at zero, both jobs produce minus 16256. Loading the descriptor moves the first offer from clock 6 to 9. It misses clock 8 and waits for 16.</desc>
<rect width="960" height="450" rx="14" fill="#102036"/>
<g font-family="DejaVu Sans, sans-serif" fill="#f3f7ff">
<text x="36" y="46" font-size="26" font-weight="bold">Three setup clocks, eight extra clocks to finish</text>
<text x="37" y="79" font-size="16" fill="#b9cce4">Reset at 0   /   Read port always ready   /   Both results equal −128 × 127 = −16,256</text>
<g font-size="15">
<text x="36" y="137" fill="#b9cce4">Clock after reset</text>''']
    for i in range(1,17):
        x = 184 + (i-1)*46
        if i%8==0:
            parts.append(f'<rect x="{x-2}" y="108" width="44" height="182" rx="5" fill="#3c3940" stroke="#ffcc61"/>')
        parts.append(f'<text x="{x+20}" y="137" text-anchor="middle">{i}</text>')
    for (codes,span,_),label,y in zip(rows['0-0-1'],('Preloaded','Explicit setup'),(155,225)):
        parts.append(f'<text x="36" y="{y+18}" font-weight="bold">{label}</text>')
        parts.append(f'<text x="36" y="{y+40}" fill="#b9cce4">{span} clocks</text>')
        for j,c in enumerate(codes[1:]):
            x = 184 + j*46
            color = '#56d6c4' if c in 'LI' else '#ffcc61' if c=='V' else '#364f6b' if c=='v' else '#95bdf9'
            ink = '#ffffff' if c=='v' else '#102036'
            parts.append(f'<rect x="{x}" y="{y}" width="40" height="48" rx="5" fill="{color}"/>')
            parts.append(f'<text x="{x+20}" y="{y+30}" text-anchor="middle" fill="{ink}" font-size="18" font-weight="bold">{c}</text>')
    parts.append('''<text x="36" y="330" fill="#56d6c4">L load  ·  I activate</text>
<text x="211" y="330" fill="#95bdf9">A B inputs  ·  T step  ·  M merge  ·  C stage</text>
<text x="581" y="330">v wait</text><text x="668" y="330" fill="#ffcc61">V publish on a receiver grant</text>
<path d="M36 356H924" stroke="#475b73"/>
<text x="36" y="389" font-size="18">The first offer moves from clock 6 to 9, just past the grant at 8.</text>
<text x="36" y="421" fill="#b9cce4">Move the receiver grant to clock 9 and both finish together. Synthetic C++ traces.</text>
</g></g></svg>''')
    return '\n'.join(parts)+'\n'


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--refresh',action='store_true')
    args = parser.parse_args()
    rows = captures()
    svg = Path(__file__).with_suffix('.svg')
    if args.refresh:
        svg.write_text(figure(rows),encoding='utf-8')
    elif svg.read_text(encoding='utf-8')!=figure(rows):
        raise ValueError('stale timing figure')
    page = ROOT/'descriptor.html'
    prefix,rest = page.read_text().split('<script id="records" type="application/json">')
    current,suffix = rest.split('</script>',1)
    data = json.dumps(rows,separators=(',',':'))
    if args.refresh:
        page.write_text(prefix+'<script id="records" type="application/json">'+data+'</script>'+suffix)
    elif data!=current:
        raise ValueError('stale trace data, review and regenerate with --refresh')
    for read in ('1','001'):
        costs = [b[1]-a[1] for key,(a,b) in rows.items() if key.endswith('-'+read)]
        print('read',read,'added clocks and counts', {n:costs.count(n) for n in sorted(set(costs))})
    print('clock 0 reset, phase 0, full reads',rows['0-0-1'])
