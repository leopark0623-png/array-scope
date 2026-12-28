"""Reproduce a signed multiply error that cancels at every output."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.mutations import FAULTS, replace_once
from verify import edges, pins, replay
from verify.edges import require

HERE = ROOT/'examples'
JOB = (HERE/'masked_job.txt').read_text()
ARGS = ('--resume 1 --trace 1 --inspect 1 --tap 1 --size 3 --order snake --stalls 1 '
        '--cache 2 --bandwidth 4 --stage 12 --read-ready 101 --write-ready 001').split()


@contextmanager
def injected():
    label,old,new = FAULTS[0]
    require(label=='sign','unexpected mutation')
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        for name in ('main.cpp','probe.cpp','stream.hpp','model.hpp','sink.hpp',
                     'address_watch.hpp','store_reference.hpp','flight_range.hpp',
                     'wire.hpp','return_monitor.hpp'):
            src = (ROOT/'src'/name).read_text()
            (tmp/name).write_text(replace_once(src,old,new) if name=='model.hpp' else src)
        for name in ('main','probe'):
            subprocess.run([*shlex.split(os.environ.get('CXX','c++')), '-std=c++17',
                            str(tmp/(name+'.cpp')),'-o',str(tmp/name)],
                           check=True, timeout=90)
        yield tmp


def stream(exe):
    return json.loads(subprocess.check_output([exe,*ARGS],input=JOB,text=True,timeout=30))


def matrices():
    (m,k,n),*rows = [list(map(int,row.split())) for row in JOB.splitlines()]
    a,b = rows[:m],rows[m:]
    require(len(b)==k and all(len(x)==k for x in a) and all(len(x)==n for x in b),'bad input')
    return a,b


def hold_examples(best, probe):
    """Pair a fixed drive with real C++ records from neighboring schedules."""
    captures = {}
    for key, control in [('early','1110011'), ('late','1100111'), ('held','1101011')]:
        case = dict(size=3, epochs=[dict(best['epochs'][0],enable=control)])
        source = pins.vectors(case)
        captures[key] = replay.drive(3,source)
        require(captures[key]==pins.verify_boundary(case,source), 'held trace drift')
    captures['schedule'] = source
    captures['inherited'] = edges.drive(case,probe)
    for key, t in [('early',3),('late',4)]:
        trial = edges.compare(case,captures[key])
        require(trial['first']['clock']==t and len(trial['frames'][t][4])==
                trial['mismatches']==4, 'unexpected timing difference')
    zero = dict(size=3,epochs=[dict(a=[[0]*3 for _ in range(2)],b=[[0]*2 for _ in range(3)],
                                    enable='1100111')])
    captures['zeroLate'] = replay.drive(3,pins.vectors(zero))
    require(captures['zeroLate']==edges.drive(zero), 'zero trace drift')
    zero['epochs'][0]['enable'] = '1101011'
    captures['zeroPins'] = pins.vectors(zero)
    return captures


def study(folder):
    from verify.masked import search, project
    a,b = matrices()
    expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    clean = stream(ROOT/'build'/'arrayscope')
    run = stream(folder/'main')
    require(clean['c']==run['c']==expected and clean['trace']==run['trace'] and
            clean['stats']==run['stats'],'output or service schedule changed')
    ok,packed,baseline = pins.replay(clean,[(a,b)])
    result,source,actual = pins.replay(run,[(a,b)])
    issue = result['stream']['issue']
    require(ok['first'] is None and issue and source==packed and
            result['tap']['input_errors']==result['tap']['latch_errors']==0,
            'fault missing or pin discrepancy')
    case = result['case']
    require(replay.drive(case['size'],source)==baseline,'clean packed replay failed')
    probe = folder/'probe'
    require(edges.drive(case,probe)==actual,'injected isolated replay differs')
    first = result['first']
    prefix = edges.witness(result)
    cut = prefix['case']
    require(edges.witness(edges.compare(cut,edges.drive(cut,probe)))==prefix,'prefix drift')
    residuals = {}

    def record(terms,trial):
        _,_,_,truth,changes = trial['frames'][-1]
        active = trial['case']['epochs'][0]
        cells = [r*case['size']+c for r in range(len(active['a']))
                 for c in range(len(active['b'][0]))]
        residuals[sum(1<<i for i in terms)] = [
            changes.get(str(i),truth[i])[4]-truth[i][4] for i in cells]

    shortened = search(result,lambda trial: edges.drive(trial,probe),record)
    require(len(residuals)==256,'fixture no longer covers every subset')
    index = first['epoch']
    e = case['epochs'][index]
    clocks = [i for i,f in enumerate(result['frames']) if f[0]==index]
    variants = []
    for key,terms in [('original',list(range(len(e['b'])))),('decoy',shortened['decoy']),
                      ('best',shortened['best'])]:
        require(terms is not None,'missing demonstration')
        tile = dict(size=case['size'],epochs=[e]) if key=='original' else project(case['size'],e,terms)
        stimuli = pins.vectors(tile)
        require(pins.verify_boundary(tile,stimuli)==replay.drive(case['size'],stimuli),
                'clean packed tile differs')
        csv = edges.drive(tile,probe)
        trial = edges.compare(tile,csv)
        if key=='original':
            require([f[1:] for f in trial['frames']]==[result['frames'][i][1:] for i in clocks],
                    'isolated tile drift')
        variants.append(dict(key=key,terms=terms,trial=trial))
    summary = dict(cycles=len(run['trace']),matrix=expected,issue=issue,first=first,
                   samples=result['samples'],mismatches=result['mismatches'],
                   clocks=clocks,absolute=[result['stream']['absolute'][i] for i in clocks],
                   residuals=residuals,reduction=shortened,variants=variants)
    best = variants[-1]['trial']['case']
    original = pins.vectors(best)
    shifted = replace_once(original, '1 1 80 2\n', '1 1 81 2\n')
    changed = replay.decode(3, shifted)
    captures = dict(original=original, shifted=shifted, clean=replay.drive(3,original),
                    moved=replay.drive(3,shifted), injected=csv, both=edges.drive(changed,probe))
    require(captures['moved']==pins.verify_boundary(changed,shifted), 'changed drive drift')
    require(edges.compare(best,captures['moved'])['mismatches']==9, 'wrong fixed comparison')
    require(edges.compare(changed,captures['both'])['mismatches']==4, 'changed fault drift')
    captures.update(hold_examples(best,probe))
    return summary,{'masked-captures.js':'const captureExamples='+json.dumps(captures,separators=(',',':'))+';\n',
                    'masked-case.json':json.dumps(best,indent=2)+'\n',
                    'masked-pins.txt':pins.vectors(best),'masked-observed.csv':csv,
                    'masked-witness.json':json.dumps(prefix,indent=2)+'\n',
                    'masked-data.js':'const maskedStudy='+json.dumps(summary,separators=(',',':'))+';\n'}


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export',type=Path,help='write regenerated fixtures to a new directory')
    parser.add_argument('--page',type=Path,help='write a new self-contained offline demo')
    args = parser.parse_args()
    with injected() as folder:
        info,files = study(folder)
    if args.export:
        args.export.mkdir()
    for name,content in files.items():
        if args.export:
            (args.export/name).write_bytes(content.encode())
        else:
            require((HERE/name).read_text()==content,'stale '+name)
    if args.page:
        from examples.mesh_phase_study import study as phase_study
        _,phase_files = phase_study()
        require(phase_files['phase-data.js']==(HERE/'phase-data.js').read_text(),'stale phase data')
        html = (ROOT/'masked.html').read_text()
        for name in ('masked-data.js','masked-view.js','masked-captures.js','masked-import.js',
                     'phase-data.js','phase-view.js','evidence-data.js','evidence-view.js'):
            tag = '<script src="examples/'+name+'"></script>'
            body = files[name] if name in files else (HERE/name).read_text()
            html = replace_once(html,tag,'<script>\n'+body+'</script>')
        with args.page.open('x',encoding='utf8') as page:
            page.write(html)
    print('First stream and replay clocks',info['issue']['cycle'],info['first']['clock'])
    print('Mismatches / samples',info['mismatches'],info['samples'])
    print(info['reduction'])
