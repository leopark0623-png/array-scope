"""Replay return-port forecast errors and check a small exact recovery bound."""
import json
import sys
from argparse import ArgumentParser
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.fetch import case
from examples.reshape import checked_bounds
from verify.restart_bound import gap

NOMINAL = '00000001'
POLICIES = {'eager':{}, 'forecast':{'forecast':NOMINAL}, 'feedback':{'feedback':3}}


def replay(mask,policy,reset=2):
    args,opts = case(resets=() if reset is None else (reset,),fetch=None,ack=mask)
    job,r = checked_bounds(args,dict(opts,tags=(2,4,4),**POLICIES[policy]))
    if job['c']!=([31,36] if reset is None else [-16256]):
        raise ValueError('incorrect publication')
    issues,returns = [],[]
    for t,e in enumerate(job['events']):
        if e[0]=='G':
            if e[4]:
                issues.append(t)
            if e[6]:
                returns.append(t)
    return [r.observed,issues,returns]


def witness(policy,waits):
    """Independent three-receipt construction, only for X=2 in this fixture.

    Force a run of disabled edges at each newly eligible response. All
    other edges serve immediately, so the cyclic boundary adds no stalls.
    """
    if policy not in ('forecast','feedback') or len(waits)!=3 or any(
            type(w) is not int or not 0<=w<8 for w in waits):
        raise ValueError('expected forecast or feedback and three waits in 0..7')
    mask = ['1']*32
    def serve(start,w):
        mask[start:start+w] = ['0']*w
        return start+w
    stale = serve(4,waits[0])
    issue_b = stale+1 if policy=='feedback' else max(stale+1,11)
    first = serve(max(7,stale+1),waits[1])
    last = serve(max(issue_b+4,first+1),waits[2])
    return ''.join(mask),[last+5,[0,3,issue_b],[stale,first,last]]


def verify_witnesses(exhaustive):
    total = 0
    for policy in ('forecast','feedback'):
        for waits in product(range(8),repeat=3):
            if not exhaustive and len(set(waits))!=1:
                continue
            mask,expected = witness(policy,waits)
            if gap(mask)!=1+max(waits) or replay(mask,policy)!=expected:
                raise ValueError((policy,waits,mask,expected))
            total += 1
    print(total,'service witnesses reproduced')


def grid(reset):
    rows = {}
    for value in range(1,256):
        mask = format(value,'08b')
        runs = [replay(mask,p,reset) for p in POLICIES]
        if reset==2:
            for p,r in zip(('forecast','feedback'),runs[1:]):
                if r[0]>witness(p,[gap(mask)-1]*3)[1][0]:
                    raise ValueError(('bound exceeded',p,mask,r))
        rows[mask] = runs
    diff = [c[0]-b[0] for a,b,c in rows.values()]
    print('reset',reset,'feedback vs forecast faster/tie/slower',
          sum(d<0 for d in diff),diff.count(0),sum(d>0 for d in diff),
          'range',min(diff),max(diff))
    for i,p in enumerate(POLICIES):
        spans = [r[i][0] for r in rows.values()]
        print(p,'worst',max(spans),'above own nominal',sum(t>rows[NOMINAL][i][0] for t in spans))
    return rows


def captures():
    rows = {str(t):grid(t) for t in (2,4)}
    # One lost grant at clock 15 within the 32-clock pattern.
    lost = NOMINAL+'00000000'+NOMINAL*2
    for t in (2,4):
        rows[str(t)][lost] = [replay(lost,p,t) for p in POLICIES]
    bounds = [[witness(p,[g-1]*3)[1][0] for p in ('forecast','feedback')] for g in range(1,9)]
    return dict(rows=rows,bounds=bounds,lost=lost)


def chart(data):
    output = ['''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="470" viewBox="0 0 960 470" role="img" aria-labelledby="title desc">
<title id="title">Why a 28-clock recovery target can fail</title>
<desc id="desc">Forecast issue. Shifting the grant phase adds four clocks. Removing the grant at 15 adds eight. All results equal minus 16,256.</desc>
<rect width="960" height="470" rx="15" fill="#102036"/>
<g font-family="DejaVu Sans, sans-serif" fill="#f1f6ff">
<text x="34" y="46" font-size="26" font-weight="bold">When does a 28-clock recovery target fail?</text>
<text x="34" y="79" fill="#bfd0e2" font-size="16">Forecast issue   /   Reset at clock 2   /   The deadline is absolute clock 30</text>
<g font-size="14"><circle cx="43" cy="115" r="6" fill="#ffac91"/><text x="57" y="120">Discard old reply</text>
<circle cx="232" cy="115" r="6" fill="#6beaca"/><text x="246" y="120">Accept new reply</text>
<rect x="421" y="109" width="12" height="12" fill="#a4c3ff"/><text x="440" y="120">Publish</text>
<text x="807" y="120">Recovery</text></g>''']
    def x(clock):
        return 174+15*clock
    for t in range(0,41,5):
        color = '#ffcf7d' if t==30 else '#374d69'
        output.append(f'<path d="M{x(t)} 150v226" stroke="{color}" stroke-dasharray="4 4"/>')
        output.append(f'<text x="{x(t)}" y="400" text-anchor="middle" font-size="14">{t}</text>')
    for n,(label,mask) in enumerate([('Nominal',NOMINAL),('Shifted phase','00010000'),('Lost grant',data['lost'])]):
        y = 183+n*80
        span,_,returns = data['rows']['2'][mask][1]
        output.append(f'<text x="34" y="{y+5}" font-size="16">{label}</text>')
        output.append(f'<path d="M{x(2)} {y}H{x(span+2)}" stroke="#8ca3bb" stroke-width="2"/>')
        for i,t in enumerate(returns+[span+2]):
            color = ['#ffac91','#6beaca','#6beaca','#a4c3ff'][i]
            shape = f'circle cx="{x(t)}" cy="{y}" r="7"' if i<3 else f'rect x="{x(t)-7}" y="{y-7}" width="14" height="14"'
            output.append(f'<{shape} fill="{color}"/><text x="{x(t)}" y="{y-14}" font-size="14" text-anchor="middle">{t}</text>')
        output.append(f'<text x="807" y="{y+6}" font-size="18" font-weight="bold">{span} clocks</text>')
    output.append('''<text x="34" y="399" font-size="14">Absolute clock</text>
<text x="34" y="446" font-size="15" fill="#bfd0e2">Synthetic C++ traces   /   Two tags, four-clock reads   /   All three publish −16,256</text>
</g></svg>''')
    return '\n'.join(output)+'\n'


def check_files(data,refresh):
    svg = Path(__file__).with_suffix('.svg')
    page = ROOT/'forecast.html'
    opening = '<script id="data" type="application/json">'
    head,body = page.read_text(encoding='utf8').split(opening)
    old,tail = body.split('</script>',1)
    records = json.dumps(data,separators=(',',':'))
    if refresh:
        svg.write_text(chart(data),encoding='utf8')
        page.write_text(head+opening+records+'</script>'+tail,encoding='utf8')
    elif svg.read_text(encoding='utf8')!=chart(data) or old!=records:
        raise ValueError('review timing diagram and service captures')


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--sweep',action='store_true')
    parser.add_argument('--refresh',action='store_true')
    flags = parser.parse_args()
    verify_witnesses(flags.sweep)
    data = captures()
    check_files(data,flags.refresh)
    if flags.sweep:
        grid(None)
