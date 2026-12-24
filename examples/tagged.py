"""Replay the cost of a second outstanding descriptor read."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.fetch import case
from examples.reshape import checked_bounds


def capture(count,period,phase,reset,delays):
    ack = '0'*phase+'1'+'0'*(period-phase-1)
    args,opts = case(resets=(reset,),fetch=None,ack=ack)
    job,r = checked_bounds(args,dict(opts,tags=(count,*delays)))
    if job['c']!=[-16256] or job['commit'][0]!=1 or r.phase!=r.observed:
        raise ValueError((count,period,phase,reset,delays,r))
    transfers = []
    for t,e in enumerate(job['events']):
        if e[0]=='G':
            if e[4]:
                transfers.append([t,'request',e[3],e[1],e[2]])
            if e[6]:
                transfers.append([t,'discard' if e[7]!=e[1] else 'install',e[5],e[7],e[8]])
        elif e[0] in ('X','I','V'):
            transfers.append([t,{'X':'reset','I':'activate','V':'publish'}[e[0]]])
    return [r.observed,job['descriptor_bytes'],job['stale_fetch'],transfers]


def study(limit):
    records = {}
    for period in range(1,limit+1):
        for phase,reset,delays in product(range(period),(1,2),[(4,4),(8,1)]):
            key = f'{period}-{phase}-{reset}-{delays[0]}'
            records[key] = [capture(n,period,phase,reset,delays) for n in (1,2)]
    return records


def plot(records):
    items = ['''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="470" viewBox="0 0 960 470" role="img" aria-labelledby="title desc">
<title id="title">A second tag can slow recovery on a busy return port</title>
<desc id="desc">Two tags save four clocks at period one. At period eight they cost eight extra clocks. Reset is at two, both reads have delay four and the receiver opens on the last clock of each period.</desc>
<rect width="960" height="470" rx="14" fill="#102036"/>
<g font-family="DejaVu Sans, sans-serif" fill="#f2f6fc">
<text x="36" y="45" font-size="26" font-weight="bold">When does a second request slot pay off?</text>
<text x="36" y="77" font-size="16" fill="#becde1">Reset at 2   /   Both reads take 4 clocks   /   One return grant on the last edge of each period</text>
<g font-size="15"><text x="36" y="121">Recovery clocks</text>
<rect x="276" y="107" width="21" height="15" fill="#9dbbf9"/><text x="307" y="121">One tag · 8 B</text>
<rect x="477" y="107" width="21" height="15" fill="#5edbc4"/><text x="508" y="121">Two tags · 16 B</text>
<text x="919" y="121" text-anchor="end" fill="#becde1">Payload storage only</text>''']
    for value in range(0,41,10):
        y = 363-5*value
        items.append(f'<path d="M75 {y}H915" stroke="#405771"/><text x="60" y="{y+5}" text-anchor="end">{value}</text>')
    for period in range(1,9):
        x = 127+104*(period-1)
        pair = records[f'{period}-{period-1}-2-4']
        for i,color in enumerate(('#9dbbf9','#5edbc4')):
            span = pair[i][0]
            y = 363-5*span
            left = x-34+36*i
            items.append(f'<rect x="{left}" y="{y}" width="32" height="{5*span}" rx="3" fill="{color}"/>')
            items.append(f'<text x="{left+16}" y="{y-7}" text-anchor="middle">{span}</text>')
        items.append(f'<text x="{x}" y="387" text-anchor="middle">{period}</text>')
    items.append('''<text x="490" y="419" text-anchor="middle">Return period (clocks)</text>
<text x="36" y="452" fill="#becde1">Synthetic C++ traces   /   Two tags send an extra request before reset. Its reply still needs a grant.</text>
</g></g></svg>''')
    return '\n'.join(items)+'\n'


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--sweep',action='store_true',help='all periods 1 through 32')
    parser.add_argument('--refresh',action='store_true',help='rebuild both displays')
    flags = parser.parse_args()
    records = study(32 if flags.sweep else 8)
    diffs = [a[0]-b[0] for a,b in records.values()]
    print(len(diffs),'pairs, two tags faster / equal / slower',
          sum(x>0 for x in diffs),diffs.count(0),sum(x<0 for x in diffs))
    print('clocks saved',min(diffs),'to',max(diffs))
    small = {k:v for k,v in records.items() if int(k.split('-')[0])<=8}
    svg = Path(__file__).with_suffix('.svg')
    page = ROOT/'tagged.html'
    opening = '<script id="data" type="application/json">'
    prefix,body = page.read_text(encoding='utf-8').split(opening)
    current,suffix = body.split('</script>',1)
    data = json.dumps(small,separators=(',',':'))
    if flags.refresh:
        page.write_text(prefix+opening+data+'</script>'+suffix,encoding='utf-8')
        svg.write_text(plot(small),encoding='utf-8')
    elif current!=data or svg.read_text(encoding='utf-8')!=plot(small):
        raise ValueError('review tag captures and timing chart')
