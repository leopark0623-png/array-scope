"""Replace a cancelled dot-product tile with different signed operands."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.split_k import run, expected, compare
from verify.publication import publication
from verify.recovery_history import history
from verify.return_lane import audit

JOBS = (
    ([[1,2,3]], [[1,2,3],[4,5,6],[7,8,9]]),
    ([[-2,3,1]], [[8,-1,0],[1,0,7],[1,2,4]]),
    ([[1,-1,2]], [[1,2,3],[3,2,1],[-3,0,3]]),
    ([[127,-128,4]], [[-128,1,2],[127,1,3],[0,0,4]]),
)
ARGS = (*JOBS[0],1,44)
READY = '00000001'


def options(edges, mode='overlap', delay=32, trace=True):
    return dict(refill='dual',queue=(2,(1,2),'01'),lane='rr',posted=('retain',3,(delay,),'01'),
                reset=edges,replace=(mode,READY,JOBS[1:len(edges)+1]),trace=trace)


def checked(edges=(),mode='overlap',delay=32,trace=True):
    opts = options(edges,mode,delay,trace)
    job = run(*ARGS,**opts)
    compare(job,expected(*ARGS,**opts))
    if trace:
        history(job)
        audit(job,opts['queue'],opts['posted'],opts['lane'])
        publication(job,JOBS,edges,READY)
    return job


def fault():
    # Change only the precedence on an edge with both ready and reset asserted.
    src = ROOT/'src'
    text = (src/'split_k.cpp').read_text()
    site = "clk.check_reset();\n                    bool fire=publish[clk.cycle%publish.size()]=='1';"
    if text.count(site)!=1:
        raise ValueError('review mutation site')
    wrong = "bool fire=publish[clk.cycle%publish.size()]=='1';\n                    if (!fire) clk.check_reset();"
    with TemporaryDirectory() as folder:
        cpp = Path(folder)/'priority.cpp'
        binary = Path(folder)/'priority'
        cpp.write_text(text.replace(site,wrong))
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')), '-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22','-I',src,cpp,'-o',binary],check=True)
        for edge in (86,88,87):
            job = run(*ARGS,binary=binary,**options((edge,)))
            good = checked((edge,))
            if edge!=87:
                compare(job,good)
    if job['c']!=[30,36,42] or good['c']!=[-12,4,25]:
        raise ValueError('priority witness changed')
    try:
        publication(job,JOBS,(87,),READY)
    except ValueError as error:
        if str(error)!='clock 87 reset priority':
            raise
        print(error,'fault published',job['c'],'expected',good['c'])
    else:
        raise ValueError('missed reset collision')


def sweep():
    faster = slower = equal = cases = clocks = partial = held = 0
    for delay in (1,4,8,16,32,64):
        clean = checked(delay=delay)
        for edge in range(clean['cycles']):
            jobs = [checked((edge,),mode,delay) for mode in ('drain','overlap')]
            for job in jobs:
                if (job['events'][:edge]!=clean['events'][:edge] or job['c']!=[-12,4,25]
                        or job['commit'][0]!=1):
                    raise ValueError((delay,edge))
                clocks += job['cycles']
            partial += jobs[0]['discarded_bytes']==8
            held += clean['events'][edge][0]=='V'
            diff = jobs[0]['cycles']-jobs[1]['cycles']
            faster += diff>0
            slower += diff<0
            equal += diff==0
            cases += 1
    print(cases,'pairs,',clocks,'clocks, overlap faster/equal/slower',faster,equal,slower)
    print(partial,'partial tiles,',held,'commit offers interrupted')
    for mode in ('drain','overlap'):
        job = checked((15,),mode)
        print(mode,job['cycles'],'clocks,',job['scratch'],'scratch bytes,',job['c'])


def tradeoff():
    # Both policies are still executing at the final candidate pulse (119).
    # Count a pair only when the same generation commits in both traces.
    rows = []
    for t in range(16,119):
        jobs = [checked((15,t,t+1),mode) for mode in ('drain','overlap')]
        if any(j['commit'][0]!=3 or j['c']!=[-32512,-1,-114] for j in jobs):
            raise ValueError(f'incomparable jobs at {t}')
        rows.append((t,jobs[0]['cycles'],jobs[1]['cycles']))
    wins = sum(d>o for t,d,o in rows)
    losses = sum(d<o for t,d,o in rows)
    print('Triple resets, overlap faster/equal/slower',wins,len(rows)-wins-losses,losses)
    return rows


def chart(rows):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="940" height="450" viewBox="0 0 940 450" role="img">',
           '<title>Clock savings from overlapping job replacement with outstanding writes</title>',
           '<rect width="940" height="450" rx="14" fill="#f7f9f7"/>',
           '<g font-family="DejaVu Sans, sans-serif" fill="#132e3b">']

    def label(x,y,words,size=15,weight=400,align='start'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{align}">{words}</text>')

    label(32,34,'ARRAYSCOPE    /    JOB REPLACEMENT',14,700)
    label(32,72,'Starting sooner can delay the final result',29,700)
    label(32,101,'Clocks saved by overlap compared with a full drain. Each bar moves the last two resets by one clock.',16)
    for tick in range(-16,33,8):
        y = 275-tick*4
        color = '#4b6368' if tick==0 else '#cfdbd9'
        svg.append(f'<path d="M60 {y}h824" stroke="{color}"/>')
        label(51,y+5,f'{tick:+}' if tick else '0',14,400,'end')
    for t,d,o in rows:
        x = 60+(t-16)*8
        delta = d-o
        color = '#007566' if delta>0 else '#b34529' if delta<0 else '#52646b'
        svg.append(f'<rect x="{x}" y="{275-max(0,delta)*4}" width="7" '
                   f'height="{max(2,abs(delta)*4)}" fill="{color}">'
                   f'<title>t = {t}, drain {d}, overlap {o}</title></rect>')
        if t in (16,30,45,60,75,90,105,118):
            label(x+3,367,t,14,700 if t==90 else 400,'middle')
    label(470,395,'Second reset clock t   /   Reset sequence (15, t, t+1)',16,700,'middle')
    label(470,428,'Synthetic INT8 tile   ·   44 B scratch   ·   12 B output staging   ·   32-clock spill delay   ·   Modeled cycles',14,400,'middle')
    return '\n'.join(svg+['</g></svg>',''])


if __name__=='__main__':
    fault()
    sweep()
    if chart(tradeoff())!=(ROOT/'examples/job_switch.svg').read_text(encoding='utf-8'):
        raise ValueError('job switch graph changed')
