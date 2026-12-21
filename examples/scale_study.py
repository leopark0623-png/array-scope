"""Reproduce every displayed resource choice in the compiled mesh."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scaling import profiles
from verify.edges import require

SHAPES = [(24,16,24),(17,16,23)]
WIDTHS = (1,2,3,4,8,16)


def workload(m,k,n):
    a = [[(71*r+31*q+13)%256-128 for q in range(k)] for r in range(m)]
    b = [[(53*q-19*c+5)%256-128 for c in range(n)] for q in range(k)]
    expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    data = ''.join(' '.join(map(str,row))+'\n' for row in [(m,k,n),*a,*b])
    return data,expected


def verify(binary,shape,width,point,data,expected):
    m,k,n = shape
    p = point['p']
    cmd = [binary,'--resume','1','--trace','1','--size',str(p),'--order',point['order'],
           '--bandwidth',str(width),'--cache',str(point['slots']),'--stage',str(point['stage'])]
    run = json.loads(subprocess.check_output(cmd,input=data,text=True,timeout=30))
    log = run['trace']
    phases = Counter(e['phase'] for e in log)
    require(run['c']==expected and run['stats']['cycles']==len(log),'bad output or length')
    require(point['used']==p*k*point['slots']+point['stage'],'bad payload')
    observed = dict(load=phases['load'],store=phases['store'],compute=phases['mac'],
                    cycles=len(log),hidden=sum(e['early'] for e in log),
                    reads=sum(len(e['data'])//2 for e in log if e['panel'] in ('A','B')))
    require(all(point[key]==v for key,v in observed.items()),f'{observed} differs from {point}')
    # Charge unused PE slots from the actual tile origins and each MAC step.
    clipped = wave = work = 0
    for edge in log:
        if edge['phase'] != 'mac':
            continue
        i,j = run['origins'][edge['tile']]
        h,w = min(p,m-i),min(p,n-j)
        t = edge['step']
        busy = sum(0<=t-r-c<k for r in range(h) for c in range(w))
        work += busy
        clipped += p*p-h*w
        wave += h*w-busy
    require((work,clipped,wave)==(m*k*n,point['clipped'],point['wave']),'bad slot accounting')
    require(work+clipped+wave+p*p*(point['load']+point['store'])==p*p*len(log),'bad total')


def outputs(binary):
    curves = []
    for shape in SHAPES:
        data,expected = workload(*shape)
        yield 'scale-'+'x'.join(map(str,shape))+'.txt',data
        for width in WIDTHS:
            points = []
            for p in range(1,11):
                curve = profiles(*shape,p,width,320)
                visible = [x for x in curve if x['used']<=256][-1:]+[x for x in curve if x['used']>256]
                for item in visible:
                    verify(binary,shape,width,item,data,expected)
                points.extend(visible)
            curves.append(dict(shape=shape,width=width,points=points))
    yield 'scale.js','window.scaleData='+json.dumps(curves,separators=(',',':'))+';\n'


if __name__=='__main__':
    for name,text in outputs(ROOT/'build/arrayscope'):
        if name.endswith('.js'):
            curves = json.loads(text.split('=',1)[1][:-2])
            points = [p for c in curves for p in c['points']]
            print(len(points),'placements',sum(p['cycles'] for p in points),'clocks')
        target = ROOT/'examples'/name
        if target.exists():
            require(target.read_bytes()==text.encode(),name+' differs')
        else:
            target.write_bytes(text.encode())
