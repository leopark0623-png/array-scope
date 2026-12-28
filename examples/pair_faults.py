"""Measure first-edge ambiguity with two and three accumulator moments."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.mac_loss import injected, replace_once
from verify import edges, pins, sum_moments
from verify.edges import require

HERE = ROOT/'examples'


def run(exe, p, values):
    h = 1 if p==4 else p
    k = h+p-1
    b = [[0]*p for _ in range(k)]
    for r in range(h):
        for c in range(p):
            b[k-1-r-c][c] = values[r*p+c]
    mask = '110110111' if p==4 else '1'*k
    case = dict(size=p,epochs=[dict(a=[[1]*k for _ in range(h)],b=b,enable=mask)])
    source = pins.vectors(case)
    clean = subprocess.check_output([ROOT/'build/replay',str(p),'--squared'],
                                    input=source,text=True,timeout=15)
    require(not sum_moments.compare(case,clean,squared=True)['first'],'clean mismatch')
    raw = subprocess.check_output([exe],input=' '.join(map(str,[p,*values]))+'\n',
                                  text=True,timeout=60)
    rows = [list(map(int,line.split())) for line in raw.splitlines()]
    return case,source,rows,[list(map(int,line.split())) for line in clean.splitlines()]


def exhaustive(values):
    # Independent oracle. Materialize every eligible set before grouping by reading.
    groups = [defaultdict(list),defaultdict(list)]
    for n in (1,2):
        for cells in combinations(range(len(values)),n):
            if any(values[i]==0 for i in cells):
                continue
            key = tuple(sum(values[i]*i**degree for i in cells) for degree in range(3))
            for size,table in enumerate(groups,2):
                table[key[:size]].append(list(cells))
    return groups


def sweep(exe,name,values):
    _,_,rows,clean = run(exe,16,values)
    require(len(rows)==32641 and rows[0]==clean[-1],'bad population')
    groups = exhaustive(values)
    stats = []
    for width,oracle in enumerate(groups,2):
        terms = sum_moments.signatures(dict(enumerate(values)),width==3)
        unique = aliases = peak = 0
        for (i,j),record in zip(combinations(range(256),2),rows[1:]):
            d = tuple(a-b for a,b in zip(rows[0][:width],record))
            found = sorted(sum_moments.candidates(terms,d))
            require([i,j] in found and found==sorted(oracle[d]),'wrong alternatives')
            if width==3:
                require(d[0]*d[2]-d[1]**2==values[i]*values[j]*(i-j)**2!=0,
                        'two nonzero omissions must exclude singles')
            unique += len(found)==1
            aliases += any(len(x)==1 for x in found)
            peak = max(peak,len(found))
        stats.append(dict(unique=unique,singleFits=aliases,peak=peak))
    print(name,stats,flush=True)
    return dict(name=name,readings=stats)


def small(exe,values,files):
    case,source,rows,clean = run(exe,4,values)
    require(len(rows)==160,'incomplete traces')
    groups = exhaustive(values)
    runs = []
    for mask in range(16):
        samples = rows[10*mask:10*mask+10]
        for t,(_,action,step,frame) in enumerate(edges.expected(case)):
            actual = [pe[4] for pe in frame[:4]]
            if step>=4:
                for i in range(4):
                    if mask>>i&1:
                        actual[i]-=values[i]
            require(samples[t][3:]==actual and samples[t][:3]==[
                sum(i**k*x for i,x in enumerate(actual)) for k in range(3)],'register mismatch')
        text = ''.join(' '.join(map(str,row[:3]))+'\n' for row in samples)
        result = sum_moments.compare(case,text,squared=True)
        diff = tuple(x-y for x,y in zip(clean[5],samples[5]))
        expected = [g[diff[:n]] for n,g in enumerate(groups,2)]
        require(result['mismatches']==(5 if any(diff) else 0),'bad mismatch span')
        if any(diff):
            f = result['first']
            ids = [[x['col'] for x in group] for group in f['candidates']]
            require(f['clock']==5 and sorted(ids)==sorted(expected[1]),'incorrect diagnosis')
        if values==[1,3,3,1] and mask==5:
            files['pair-pins.txt']=source
            files['pair-recording.txt']=text
        runs.append(dict(samples=samples,options=expected))
    return dict(products=values,runs=runs)


def study():
    files = {}
    with injected('pair_faults.cpp') as exe:
        cases = [small(exe,v,files) for v in ([1,2,1,-1],[1,-2,1,-1],[1,3,3,1],
                                               [1,-3,3,1],[1,-3,3,-1])]
        stats = [sweep(exe,'Uniform',[1]*256),
                 sweep(exe,'Mixed',[1,3,3,1,-2,2,-1,4]*32)]
    data = dict(cases=cases,stats=stats)
    files['pair-data.js']='const pairData='+json.dumps(data,separators=(',',':'))+';\n'
    return files


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page',type=Path)
    args = parser.parse_args()
    for name,content in study().items():
        require((HERE/name).read_bytes()==content.encode(),'stale '+name)
    if args.page:
        html = (ROOT/'pair-faults.html').read_text()
        for name in ('pair-data.js','pair-faults.js'):
            html = replace_once(html,'<script src="examples/'+name+'"></script>',
                                '<script>\n'+(HERE/name).read_text()+'</script>')
        with args.page.open('x',encoding='utf8') as f:
            f.write(html)
