"""Reproduce a one-clock deadline miss on the shared response port."""
from argparse import ArgumentParser
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.reshape import checked_bounds
from verify.descriptor import audit_setup
from verify.split_k import run


def case(delay=6, mode='overlap', resets=(17,), fetch=4, ack='1'):
    args = ([[2,3]],[[5,6],[7,8]],1,20,('1','1','1'))
    new = ([[-128]],[[127]])
    opts = dict(descriptor=True,fetch=fetch,reset=resets,posted=('address',2,(delay,1),ack),
                replace=(mode,'1',[new]*len(resets),[1]*len(resets)))
    return args,opts


def compare_policies():
    for latency in range(1,65):
        rows = [checked_bounds(*case(latency,mode)) for mode in ('overlap','drain')]
        # Hand count from X. Two five-edge fetches, activation and six
        # data/publication edges. A late receipt must precede publication.
        receipt = max(18,16+latency)
        overlap = max(17+int(receipt in (22,27)), receipt+1-17)
        drain = receipt-17+17
        for (job,bounds),target in zip(rows,[overlap,drain]):
            if (job['c']!=[-16256] or job['returns']!=[[receipt,0,'W',0,1,10,12]]
                    or bounds.observed!=target or bounds.phase!=target):
                raise ValueError((latency,bounds,target))
        yield latency,rows


def mutation():
    """Make a temporary build that grants both replies on the same clock."""
    with TemporaryDirectory() as tmp:
        src = Path(tmp)/'src'
        shutil.copytree(ROOT/'src',src)
        header = src/'posted.hpp'
        code = header.read_text()
        site = '(it==pending.end() || it->due>t);'
        if code.count(site)!=1:
            raise ValueError('review descriptor grant mutation')
        header.write_text(code.replace(site,'(it==pending.end() || it->due>=t);'))
        exe = Path(tmp)/'double'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22',src/'split_k.cpp','-o',exe],check=True)
        args,opts = case()
        bad = run(*args,**opts,binary=exe)
        good,_ = checked_bounds(args,opts)
        if bad['c']!=good['c'] or (bad['commit'],good['commit'])!=([1,34],[1,35]):
            raise ValueError('changed counterexample')
        try:
            audit_setup(bad,args,opts)
        except ValueError as e:
            if str(e)!='clock 22 descriptor response':
                raise
            print('Rejected double grant at clock 22. Both values',bad['c'][0],
                  'faulty commit 34, legal commit 35')
        else:
            raise ValueError('undetected double grant')


def plot(rows):
    """Use the first sixteen delays, where both misses are lane collisions."""
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="470" viewBox="0 0 960 470" role="img" aria-labelledby="title desc">
<title id="title">A later memory reply can let the next job finish earlier</title>
<desc id="desc">At delays 6 and 11, a spill takes a descriptor return slot. Recovery takes 18 clocks there and 17 elsewhere across the first 16 delays. Waiting for the spill before setup takes 18 to 32 clocks.</desc>
<rect width="960" height="470" rx="14" fill="#102036"/>
<g font-family="DejaVu Sans, sans-serif" fill="#f2f6fc">
<text x="36" y="45" font-size="25" font-weight="bold">A later reply can let the next job finish earlier</text>
<text x="37" y="77" font-size="16" fill="#becde1">Reset at clock 17   /   4-clock configuration latency   /   One shared response port</text>
<g font-size="15"><text x="38" y="123">Recovery clocks</text>
<path d="M290 118h30" stroke="#9dbbf9" stroke-width="4"/><text x="332" y="123">Drain first</text>
<path d="M471 118h30" stroke="#59dfc3" stroke-width="4"/><text x="513" y="123">Overlap</text>
<circle cx="667" cy="118" r="6" fill="#ffce75"/><text x="683" y="123">Contested response</text>''']
    for y in (17,20,24,28,32):
        h = 350-12*(y-17)
        parts.append(f'<path d="M75 {h}H914" stroke="#415873"/><text x="60" y="{h+5}" text-anchor="end">{y}</text>')
    for i,color in [(1,'#9dbbf9'),(0,'#59dfc3')]:
        points = []
        for delay,pair in rows[:16]:
            x = 92+53*(delay-1)
            y = 350-12*(pair[i][1].observed-17)
            points.append(f'{x},{y}')
        parts.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="3"/>')
        for (delay,pair),point in zip(rows,points):
            x,y = point.split(',')
            conflict = i==0 and pair[i][1].observed==18
            fill = '#ffce75' if conflict else color
            parts.append(f'<circle cx="{x}" cy="{y}" r="{7 if conflict else 4}" fill="{fill}"/>')
            if not i:
                parts.append(f'<text x="{x}" y="384" text-anchor="middle" fill="{fill}">{delay}</text>')
            if conflict:
                parts.append(f'<text x="{x}" y="318" text-anchor="middle" fill="{fill}">18</text>')
    parts.append('''<text x="490" y="417" text-anchor="middle">Old write latency (clocks)</text>
<text x="37" y="451" fill="#becde1">Synthetic C++ traces   /   At delays 5, 6 and 7 the overlap path takes 17, 18 and 17 clocks.</text>
</g></g></svg>''')
    return '\n'.join(parts)+'\n'


def replay(delay):
    for mode in ('overlap','drain'):
        job,bounds = checked_bounds(*case(delay,mode))
        print(mode,bounds,'value',job['c'][0])
        print('clock  event  accepted  payload   spill receipt')
        for t,e in enumerate(job['events']):
            if t>=16:
                receipt = next((r[5:] for r in job['returns'] if r[0]==t),'-')
                print(f'{t:5}  {e[0]:5}  {e[4]:8}  {str(e[5:]):9} {receipt}')


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--delay',type=int,default=6,choices=range(1,65))
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--refresh',action='store_true',help='regenerate the timing plot')
    flags = parser.parse_args()
    if flags.check or flags.refresh:
        rows = list(compare_policies())
        print(len(rows),'delay pairs verified')
        mutation()
        svg = Path(__file__).with_suffix('.svg')
        if flags.refresh:
            svg.write_text(plot(rows),encoding='utf-8')
        elif svg.read_text(encoding='utf-8')!=plot(rows):
            raise ValueError('review shared response plot')
    else:
        replay(flags.delay)
