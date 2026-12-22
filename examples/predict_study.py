"""Compare two causal controllers with immediate issue and an offline oracle."""
import argparse
import csv
import io
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.launch_study import capture, FLIGHTS, MASKS, CUTS
from verify.edges import require
from verify.launch import plan
from verify.prediction import decisions

FIELDS = ('id','terms','flight','flip','ready','reset','guard','bits','rotate',
          'immediate','feedback','probe','offline','holds','probe_holds','probes')


def cases():
    for f,m,z,g,b,r in product(FLIGHTS,MASKS,CUTS,(2,4,7),(0,1),(False,True)):
        yield (8,f,m,z,g,b,r),'-'.join(map(str,f)),0
    for f,m,flip in product(FLIGHTS[:2],MASKS,(0,*range(20,61,4))):
        flight = tuple(f[(t+int(t>=flip))%2] for t in range(64)) if flip else f
        yield (32,flight,m,0,2,0,True),'-'.join(map(str,f)),flip


CASES = list(cases())


def compare(binary,index):
    args,pattern,flip = CASES[index]
    n,_,mask,reset,guard,bits,rotate = args
    job,a,base = capture(binary,*args)
    end,holds,_ = plan(job,a[-1][2])
    runs = {'immediate':base}
    tracks = [a]
    for name,mode in [('feedback',0),('probe',4),('offline',None)]:
        opts = {} if mode is None else {'predict':(reset+1,mode)}
        manual = holds if mode is None else ()
        other,terms,run = capture(binary,*args,manual,**opts)
        require(job==other and base['trace'][:job.begin]==run['trace'][:job.begin],
                'changed prelude')
        require(terms[-1][2]>=end,'beat offline minimum')
        if mode is not None:
            require((run['predict_from'],run['probe_every'])==opts['predict'],'policy missing')
            replay = capture(binary,*args,run.get('defer_issue',()))[2]
            clean = {k:v for k,v in run.items() if k not in ('predict_from','probe_every')}
            require(clean==replay,'manual playback diverged')
        runs[name] = run
        tracks.append(terms)
    clocks = [run['stats']['cycles'] for run in runs.values()]
    require(clocks[-1]==end+3 and clocks[-1]<=clocks[0],'offline mismatch')
    logs = [list(decisions(runs[k])) for k in ('feedback','probe')]
    row = [index,n,pattern,flip,mask,reset,guard,bits,int(rotate),*clocks,
           *(len(runs[k].get('defer_issue',())) for k in ('feedback','probe')),
           sum(a[-1]=='probe' for a in logs[1])]
    return row,tracks,logs,runs


def outputs(binary):
    stream = io.StringIO()
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow(FIELDS)
    examples = {}
    for index in range(len(CASES)):
        row,tracks,logs,_ = compare(binary,index)
        writer.writerow(row)
        if index in DEMOS:
            examples[index] = (row,tracks,logs)
    yield 'predict.csv',stream.getvalue()
    template = (HERE/'predict.template').read_text()
    yield '../predict.html',template.replace('PREDICTION_DATA',json.dumps(examples,separators=(',',':')))


DEMOS = (492,262,404,463,480,448,242,432)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--capture',nargs=2,metavar=('ID','POLICY'))
    opts = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    if opts.capture:
        key,name = opts.capture
        if key not in map(str,range(len(CASES))) or name not in FIELDS[9:13]:
            parser.error('use ID 0..503 and immediate, feedback, probe or offline')
        print(json.dumps(compare(binary,int(key))[3][name]))
    else:
        for path,data in outputs(binary):
            if opts.check:
                require((HERE/path).read_bytes()==data.encode(),path+' differs')
                print('Verified',path)
            else:
                (HERE/path).write_bytes(data.encode())
