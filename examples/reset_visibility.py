"""Plot when a planned trace reset can be seen in a no-reset C++ run."""
from collections import Counter
from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.peer_audit import TINY, workload, measure
from verify.diagnose import require
from verify.peer_audit import audit, export


def sweep():
    src = workload()
    job = measure(*src,TINY)
    count = len(job['coupled'])
    cells = []
    for t in range(count):
        plan = replace(TINY,resets=(t,))
        indirect = audit(export(job,plan,workload=src[:2]))
        direct = audit(export(job,plan,workload=src[:2],record_reset=True))
        require(direct.edge==t and direct.changes.get('reset')==[1,0],'missed reset bit')
        cells.append(indirect.edge-t if indirect.changes else None)
    return cells


def draw(cells):
    counts = Counter(cells)
    n = len(cells)
    require(n==96 and counts=={0:8,1:51,None:37},'changed visibility')
    visible = n-counts[None]
    print(f'Port differences {visible}/{n}, reset probe {n}/{n}, delays {counts}')
    ink,green,blue,grey = '#163447','#00675c','#355b9e','#dfE7eb'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="430" viewBox="0 0 840 430">',
           f'<rect width="840" height="430" rx="14" fill="#f5f8fa"/><g font-family="DejaVu Sans,sans-serif" fill="{ink}">']

    def label(x,y,text,size=15,color=ink,weight=400,anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{text}</text>')

    def box(x,y,w,h,color):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{color}"/>')

    label(29,35,'Can the port history reveal a missing reset?',23,weight=700)
    label(29,61,'Each cell is one planned reset edge. The synthetic C++ capture has no trace reset.')
    for i,(name,value) in enumerate([('Requests + ports',visible),('With reset bit',n)]):
        y = 82+i*32
        label(29,y+15,name,weight=700)
        box(208,y,528,18,grey)
        box(208,y,528*value/n,18,green)
        label(812,y+15,f'{value}/{n}',weight=700,anchor='end')
    label(29,170,'First difference without the reset bit',17,weight=700)
    for t,delay in enumerate(cells):
        x,y = 29+49*(t%16),185+32*(t//16)
        box(x,y,45,28,{0:green,1:blue,None:grey}[delay])
        label(x+22,y+19,t,14,ink if delay is None else 'white',700,'middle')
    for x,color,key,name in [(29,green,0,'Same edge'),(249,blue,1,'Next edge'),(484,grey,None,'Identical port history')]:
        box(x,393,17,17,color)
        label(x+25,407,f'{name} ({counts[key]})')
    return '\n'.join(svg+['</g></svg>',''])


if __name__=='__main__':
    path = ROOT/'examples'/'reset_visibility.svg'
    svg = draw(sweep())
    if sys.argv[1:]==['--write']:
        path.write_text(svg)
    require(path.read_text()==svg,'stale reset map')
