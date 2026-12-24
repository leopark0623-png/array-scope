"""Compare C++ accumulator builds and count transitions at the register boundary."""
import argparse
import json
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.edges import require
from verify.lineage import locate

BUILD = ROOT/'build'
WIDTHS = (32,23,22)


def workload(kind, p):
    rng = random.Random(32640+p)
    def matrix(h,w):
        return [[rng.randint(-128,127) for _ in range(w)] for _ in range(h)]
    if kind == 'Random':
        return matrix(p,128),matrix(128,p)
    a = [[-128]*128 for _ in range(p)]
    def operand(t):
        if kind == 'Maximum':
            return -128
        if kind == 'Minimum':
            return 127
        if kind == 'Cross zero':
            return (1,-2,2,-1)[t%4]
        if kind == 'One step below':
            return -127 if t==127 else -128
        raise ValueError(kind)
    return a,[[operand(t)]*p for t in range(128)]


def run_pair(a,b,p,extra=()):
    args = ['--resume','1','--trace','1','--inspect','1','--stalls','1',
            '--size',str(p),'--bandwidth','8','--read-ready','101','--write-ready','001',*extra]
    source = ' '.join(str(x) for row in [[len(a),len(b),len(b[0])],*a,*b] for x in row)
    def run(name):
        return subprocess.check_output([BUILD/name,*args],input=source,text=True,timeout=30)
    compact = run('arrayscope22')
    require(compact == run('arrayscope'),'whole stream differs')
    data = json.loads(compact)
    require(locate(data,[(a,b)]) is None,'mesh prefix mismatch')
    expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    require(data['c']==expected,'wrong retirement')
    return data


def activity(run):
    """One complete tile from zero. Stop before clearing the retired tile."""
    p = run['size']
    require(run['origins']==[[0,0]] and run['stats']['resets']==0,'need one uninterrupted tile')
    prior = [0]*(p*p)
    flips = [0]*len(WIDTHS)
    macs = holds = endpoints = 0
    history = []
    for frame in run['inspection']:
        clock = frame['cycle']
        hold = run['trace'][clock]['phase']=='stall'
        holds += hold
        at = []
        for i,(valid,x,other,y,value) in enumerate(frame['cells']):
            update = valid and other and not hold
            macs += int(update)
            endpoints += int(update and value==2**21)
            require(value==prior[i]+(x*y if update else 0),'unexpected sum change')
            at.append(value)
        for j,w in enumerate(WIDTHS):
            flips[j] += sum(((a^b) & ((1<<w)-1)).bit_count() for a,b in zip(prior,at))
        prior = at
        history.append([clock,int(hold),*frame['cells'][0],*flips])
    require(macs==p*p*run['k'],'lost operation')
    return dict(p=p,clocks=run['stats']['cycles'],holds=holds,macs=macs,
                samples=len(history)*p*p,flips=flips,endpoint_writes=endpoints),history


def generate():
    rows,tracks = [],{}
    for p in (1,4,16):
        for kind in ('Maximum','One step below','Minimum','Cross zero','Random'):
            row, history = activity(run_pair(*workload(kind,p),p))
            require(row['endpoint_writes']==(p*p if kind=='Maximum' else 0),'endpoint count')
            rows.append(dict(kind=kind,**row))
            if p==4:
                tracks[kind] = history
    return dict(widths=WIDTHS,rows=rows,tracks=tracks)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    result = generate()
    path = Path(__file__).with_name('accumulator.js')
    text = 'const study = '+json.dumps(result,separators=(',',':'))+';\n'
    if args.check:
        require(path.read_text()==text,'stale accumulator.js')
    else:
        with path.open('x') as f:
            f.write(text)
    for row in result['rows']:
        print(row['p'],row['kind'],row['clocks'],row['holds'],row['flips'])
    print({key:sum(row[key] for row in result['rows'])
           for key in ('clocks','samples','macs','endpoint_writes')})
