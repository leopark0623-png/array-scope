"""Reproduce a one-bit generation alias and sweep every second reset edge."""
from pathlib import Path
import argparse
import os
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.recovery_history import history
from verify.return_lane import audit
from verify.split_k import compare, expected, run

DOT = ([[-7,9,2]], [[4],[6],[-8]], 1, 18)
GLOBAL = dict(posted=('global',2,(1,1,20,1,1,1,1,1),'1'))
SHARED = dict(refill='dual',queue=(2,(2,1),'01'),
              posted=('retain',2,(9,3,11,1),'01'),lane='rr')


def checked(args, **opts):
    job = run(*args,**opts)
    compare(job,expected(*args,**opts))
    if job['events'] and opts.get('posted'):
        history(job)
        if opts.get('lane'):
            audit(job,opts['queue'],opts['posted'],opts['lane'])
    return job


def witness():
    # Toggling the relative age bit is equivalent to comparing one-bit
    # issue and current generation tags after each reset.
    src = ROOT/'src'
    site = 'for (auto& e:pending) e.stale=true;'
    text = (src/'posted.hpp').read_text()
    if text.count(site) != 1:
        raise ValueError('review mutation site')
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        for name in ('split_k.cpp','spill_port.hpp'):
            (tmp/name).write_bytes((src/name).read_bytes())
        (tmp/'posted.hpp').write_text(text.replace(site,site.replace('true','!e.stale')))
        binary = tmp/'toggle'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')), '-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22', '-I',src,tmp/'split_k.cpp','-o',binary],
                       check=True)
        for reset in ((),(12,),(13,),(12,13)):
            good = checked(DOT,reset=reset,**GLOBAL)
            bad = run(*DOT,reset=reset,binary=binary,**GLOBAL)
            if len(reset)<2:
                compare(bad,good)
    if (good['c'],bad['c'],good['cycles'],bad['cycles']) != ([10],[64],47,43):
        raise ValueError('numerical witness changed')
    try:
        history(bad)
    except ValueError as error:
        if str(error) != 'clock 18 address 0 still owned by store 2':
            raise
        print(error)
    else:
        raise ValueError('missed same-address violation')
    for name,job in [('sticky',good),('toggle',bad)]:
        print(name, job['cycles'], 'clocks, output', job['c'])
        for t,tag,kind,pos,old,x,y in job['returns']:
            if 2<=tag<=4:
                print(f'  clock {t:2}  {kind}{tag}  value {x:3}  cancelled {old}')
    return good,bad


def diagram(good,bad):
    """Show the order of three responses. Equal spacing denotes event order."""
    ink = '#14333d'
    muted = '#466069'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="940" height="414" viewBox="0 0 940 414" role="img">',
           '<title>Two resets let a late store overwrite a newer value in the faulty build</title>',
           '<rect width="940" height="414" fill="#f4f6f3" rx="14"/>',
           '<g font-family="DejaVu Sans, sans-serif">']

    def label(x,y,words,size=16,color=ink,weight=400):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}">{words}</text>')

    label(24,32,'ARRAYSCOPE   /   SPLIT-K     +     RESET RECOVERY',14,'#11695e',700)
    label(24,70,'Which write survives two resets?',30,ink,700)
    label(24,99,'W2 starts at clock 11. Resets at 12 and 13 interrupt the controller. Both writes target address 0.',16)
    for job,y,name,accent in [(good,124,'Sticky bit','#006652'),(bad,245,'Toggle fault','#ab3424')]:
        label(24,y+36,name,18,accent,700)
        label(24,y+65,f"{job['cycles']} clocks",16,muted)
        sequence = [r for r in job['returns'] if r[1] in (2,3,4)]
        for i,(t,tag,op,_,_,value,_) in enumerate(sequence):
            x = 182+i*200
            bg = {2:'#ffe3c6',3:'#cdece4',4:'#dfe7ef'}[tag]
            svg.append(f'<rect x="{x}" y="{y}" width="174" height="90" rx="9" fill="{bg}"/>')
            label(x+13,y+27,f'{op}{tag}  /  clock {t}',16,ink,700)
            action = {2:'Old write',3:'New write',4:'Reload'}[tag]
            label(x+13,y+62,f'{action}  {value}',18)
            svg.append(f'<path d="M{x+178} {y+45}h17m-6 -6l6 6 -6 6" stroke="{muted}" stroke-width="2" fill="none"/>')
        label(792,y+29,'OUTPUT',14,muted,700)
        label(792,y+66,job['c'][0],30,accent,700)
    label(24,371,'The remaining products add 54 and subtract 16. Reloading 26 instead of −28 changes the result by 54.',16)
    label(24,398,'Synthetic C++ simulation  /  Response order shown left to right  /  Spacing is independent of time',14,muted)
    return '\n'.join(svg+['</g></svg>',''])


def sweep():
    runs = clocks = repeated = 0
    for args,opts in [(DOT,GLOBAL), ((*DOT[:3],34),SHARED),
                      ((*DOT[:3],2),dict(spill=('fence',(12,3,1),'01'))),
                      ((*DOT[:3],2),dict(spill=('drain',(12,3,1),'01')))]:
        clean = checked(args,**opts)
        start = runs
        for first in range(clean['cycles']):
            prefix = checked(args,reset=first,**opts)
            # A second pulse can arrive after the clean job would have ended.
            for second in range(first+1,prefix['cycles']):
                job = checked(args,reset=(first,second),**opts)
                if (job['resets']!=2 or job['events'][second][0]!='X'
                        or job['events'][:second]!=prefix['events'][:second]
                        or job['c']!=[10]):
                    raise ValueError((opts,first,second))
                if prefix['events'][second][0] in ('D','F'):
                    repeated += 1
                runs += 1
                clocks += job['cycles']
        print(opts,runs-start,'pairs')
    print(runs,'pairs,',clocks,'clocks,',repeated,'second resets in D/F')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-svg',action='store_true',help='regenerate the response diagram')
    args = parser.parse_args()
    data = diagram(*witness())
    image = ROOT/'examples/reset_order.svg'
    if args.write_svg:
        image.write_text(data,encoding='utf-8')
    else:
        if image.read_text(encoding='utf-8') != data:
            raise ValueError('response diagram changed')
        sweep()
