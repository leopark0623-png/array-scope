"""Compare same-edge recordings with a selected probe on a second execution."""
import argparse
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.mac_loss import injected, replace_once
from examples.pair_faults import exhaustive
from verify import compact, edges, pins, sum_moments
from verify.edges import require

HERE = ROOT/'examples'


def run(exe, side, left, values):
    h = 1 if side==5 else side
    k = h+side-1
    b = [[0]*side for _ in range(k)]
    for r in range(h):
        for c in range(side):
            b[k-1-r-c][c] = values[r*side+c]
    enable = '11011101111' if h==1 else '1'*k
    case = dict(size=side,epochs=[dict(a=[[left]*k for _ in range(h)],b=b,enable=enable)])
    source = pins.vectors(case)
    clean = subprocess.check_output([ROOT/'build/replay',str(side),'--compact'],
                                    input=source,text=True,timeout=15)
    require(not compact.compare(case,clean)['first'],'clean replay mismatch')
    raw = subprocess.check_output([exe,'--compact'],text=True,timeout=60,
                                  input=' '.join(map(str,[left,side,*values]))+'\n')
    return case,source,[list(map(int,line.split())) for line in raw.splitlines()],clean


def probe_repeat(first, alternatives, repeat, unchanged):
    """A selected bit resolves the second execution only."""
    require(len(alternatives)==2,'two candidates required')
    index = alternatives[0][0]
    require(index not in alternatives[1],'not a separating probe')
    if first!=repeat:
        return None
    return alternatives[0 if index in unchanged else 1]


def sweep(exe,name,left,values):
    case,_,rows,clean = run(exe,16,left,values)
    products = [x*left for x in values]
    require(len(rows)==32641 and all(products),'need every nonzero pair')
    base = rows[0]
    frame = list(edges.expected(case))[-1][3]
    require(base[3]==int(clean.splitlines()[-1],16) and base[:3]==[
        sum(i**d*pe[4] for i,pe in enumerate(frame)) for d in range(3)],'baseline drift')
    before = compact.unpack(base[3])
    oracle = exhaustive(products)[1]
    terms = compact.contributions(dict(enumerate(products)))
    # Independent enumeration also checks all single contributions and cross-size ties.
    known = {}
    for n in (1,2):
        for group in combinations(range(256),n):
            key = tuple(sum(products[i]*pow(i,d) for i in group)%257 for d in range(4))
            require(any(key) and key not in known,'compact collision')
            known[key] = group
    probes = {}
    for pair,record in zip(combinations(range(256),2),rows[1:]):
        i,j,a,b,c,word = record
        require((i,j)==pair,'wrong unchanged registers')
        delta = compact.difference(before,compact.unpack(word))
        require(known.get(delta)==pair and compact.locate(terms,delta)==[i,j],
                'wrong compact diagnosis')
        exact = tuple(x-y for x,y in zip(base,[a,b,c]))
        require([i,j] in oracle[exact],'exact mismatch')
        probes[pair] = (exact,(i,j))
    tied = 0
    for d,options in oracle.items():
        if len(options)==1:
            continue
        require(len(options)==2,'unexpected multiplicity')
        for original,other in (options,options[::-1]):
            same = probe_repeat(d,options,*probes[tuple(original)])
            switched = probe_repeat(d,options,*probes[tuple(other)])
            absent = probe_repeat(d,options,(0,0,0),())
            require(same==original and switched==other and absent is None,'repeat control')
            tied += 1
    print(name,'verified pairs',len(probes),'three-sum ties',tied,flush=True)
    return dict(name=name,tied=tied,pairs=len(probes))


def small(exe,values,files):
    case,source,rows,clean = run(exe,5,1,values)
    require(len(rows)==32*12,'bad fixture size')
    runs = []
    for mask in range(32):
        samples = rows[12*mask:12*mask+12]
        for t,(_,_,step,frame) in enumerate(edges.expected(case)):
            expected = [x[4] for x in frame]
            if step>=5:
                for i in range(5):
                    if mask>>i&1:
                        expected[i]-=values[i]
            require(samples[t][4:]==expected[:5] and
                    samples[t][:3]==[sum(x*i**d for i,x in enumerate(expected)) for d in range(3)]
                    and compact.unpack(samples[t][3])==compact.signature(expected),'wrong trace')
        capture = ''.join(f'{row[3]:09x}\n' for row in samples)
        result = compact.compare(case,capture)
        f = result['first']
        cells = [item['col'] for item in f['candidate']] if f else []
        actual = [i for i,x in enumerate(values) if x and mask>>i&1]
        if len(actual)<=2:
            require(cells==actual,'wrong short candidate')
        if len(actual)<=4:
            require(bool(f)==bool(actual),'missed detection')
        if f:
            require(f['clock']==6 and result['mismatches']==6,'bad persistence')
        if mask==0:
            require(clean==capture,'fault-free trace drift')
        if values==[1,3,3,1,0] and mask in (5,10):
            files['compact-pins.txt']=source
            files['compact-'+('first' if mask==5 else 'switched')+'.txt']=capture
        runs.append(dict(rows=samples,candidate=cells))
    return dict(products=values,runs=runs)


def study():
    files = {}
    with injected('pair_faults.cpp') as exe:
        cases = [small(exe,v,files) for v in ([1,3,3,1,0],[1,-4,6,4,-1],[1,-4,6,-4,1])]
        stats = [sweep(exe,'Uniform',1,[1]*256),
                 sweep(exe,'Mixed',1,[1,3,3,1,-2,2,-1,4]*32),
                 sweep(exe,'Signed extremes',-128,[-128,127,-3,47,2,-17,8,-1]*32)]
    files['compact-data.js']='const compactData='+json.dumps(
        dict(cases=cases,stats=stats),separators=(',',':'))+';\n'
    return files


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page',type=Path)
    args = parser.parse_args()
    for name,content in study().items():
        require((HERE/name).read_bytes()==content.encode(),'stale '+name)
    if args.page:
        html = (ROOT/'compact.html').read_text()
        for name in ('compact-data.js','compact.js'):
            html = replace_once(html,'<script src="examples/'+name+'"></script>',
                                '<script>\n'+(HERE/name).read_text()+'</script>')
        with args.page.open('x',encoding='utf8') as f:
            f.write(html)
