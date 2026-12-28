"""Measure how much timing information survives each observation."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.masked import ARGS, HERE, matrices
from verify import edges, mesh_phase, pins, replay
from verify.edges import require


def jobs():
    a,b = matrices()
    yield 'signed',a,b
    for key,x,y in [('varying',None,0),('constant',2,-3),('zero',0,0)]:
        yield key,[[x if x is not None else j+1 for j in range(len(row))] for row in a],[
            [y]*len(row) for row in b]


def stream(a,b):
    rows = [[len(a),len(b),len(b[0])],*a,*b]
    data = ''.join(' '.join(map(str,row))+'\n' for row in rows)
    return json.loads(subprocess.check_output([ROOT/'build/arrayscope',*ARGS],input=data,
                                               text=True,timeout=30))


def measure(key,a,b):
    run = stream(a,b)
    report,source,original = pins.replay(run,[(a,b)])
    case = report['case']
    require(replay.drive(3,source)==original,'packed driver differs from stream')
    bits = mesh_phase.drive(3,source)
    require(not mesh_phase.compare(case,bits)['differences'],'baseline phase drift')
    absolute = report['stream']['absolute']
    epochs = case['epochs']
    trials = []
    files = {}
    for t in range(1,len(absolute)):
        left,right = report['frames'][t-1:t+1]
        if {left[1],right[1]}!={'0','1'}:
            continue
        require(absolute[t]==absolute[t-1]+1,'nonadjacent stream clocks')
        idx = left[0]
        e = epochs[idx]
        mask = e['enable']
        i = t-2-sum(1+len(prev['enable']) for prev in epochs[:idx])
        require(mask[i:i+2]==left[1]+right[1],'local clock drift')
        changed = dict(size=3,epochs=epochs.copy())
        changed['epochs'][idx] = dict(e,enable=mask[:i]+right[1]+left[1]+mask[i+2:])
        other = pins.vectors(changed)
        csv = replay.drive(3,other)
        require(csv==edges.drive(changed) and edges.compare(changed,csv)['first'] is None,
                'neighbor replay differs from independent prefixes')
        measured = mesh_phase.drive(3,other)
        require(not mesh_phase.compare(changed,measured)['differences'],'neighbor phase drift')
        decoded = mesh_phase.compare(case,measured)
        require(decoded['differences']==2 and decoded['first']['clock']==t-1 and
                [j for j,(x,y) in enumerate(zip(bits,measured)) if x!=y]==[t-1],
                'wrong phase localization')
        actual = edges.compare(case,csv)
        require(all(not f[4] for j,f in enumerate(actual['frames']) if j!=t-1),
                'difference escaped the timing window')
        flags = [False]*5
        for p,got in actual['frames'][t-1][4].items():
            flags = [old or x!=y for old,x,y in zip(flags,left[3][int(p)],got)]
        require((csv!=original)==any(flags),'raw CSV comparison drift')
        # Show one cell around both edges. The metrics cover every cell.
        window = []
        for j in range(t-2,t+1):
            f = actual['frames'][j]
            window.append(dict(clock=absolute[j],expected=f[3][0],observed=f[4].get('0',f[3][0]),
                               bit=int(bits[j]),other=int(measured[j])))
        trials.append(dict(tile=idx,replay=t-1,control=mask[i:i+2],cells=actual['mismatches'],
                           valid=flags[0] or flags[2],data=flags[1] or flags[3],sums=flags[4],
                           full=any(flags),phase=bits[t-1]!=measured[t-1],window=window))
        if key=='zero' and absolute[t-1]==29:
            require(csv==original and other!=source,'lost identical-CSV example')
            files = {'phase-request.txt':source,'phase-early.txt':other}
    totals = {name:sum(t[name] for t in trials) for name in ('valid','data','sums','full','phase')}
    return dict(name=key,samples=report["samples"],trials=trials,totals=totals),files


def study():
    results = []
    for key,a,b in jobs():
        result,files = measure(key,a,b)
        results.append(result)
    require(files,'missing zero-input example')
    files['phase-data.js'] = 'const phaseStudy='+json.dumps(results,separators=(',',':'))+';\n'
    return results,files


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export',type=Path,help='write fixtures into a new directory')
    args = parser.parse_args()
    results,files = study()
    if args.export:
        args.export.mkdir()
    for name,text in files.items():
        if args.export:
            (args.export/name).write_bytes(text.encode())
        else:
            require((HERE/name).read_bytes()==text.encode(),'stale '+name)
    for r in results:
        print(r['name'],len(r['trials']),r['totals'])
