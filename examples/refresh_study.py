"""Replay phase changes without giving the controller a latency table."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.regret_study import GRID
from examples.refresh_cases import fresh, validation
from examples.launch_study import capture
from verify.edges import require
from verify.prediction import decisions

CASES = [(args,pair,str(flip)) for args,pair,flip in GRID]
CASES.extend((args,'-'.join(map(str,pair)),' '.join(map(str,edges)) or '0')
             for args,pair,edges in [*fresh(),*validation()])
HEADER = ('id terms flight flips ready reset guard bits rotate range refresh '
          'extra_waits missed_phase first range_delay refresh_delay once').split()


def compare(binary,index):
    args,pair,flips = CASES[index]
    n,table,mask,cut,guard,bits,rotate = args
    def run_budget(budget):
        _,_,run = capture(binary,*args,predict=(cut+1,0),sample='range',refresh_budget=budget)
        require(run.get('refresh_budget',0)==budget and run['predict_from']==cut+1
                and run['sample_at']=='range' and not run['probe_every']
                and 'max_age' not in run,'wrong configuration')
        require(len(run['training'])==n and all(lo<=table[i%len(table)]<=hi
                for t,i,lo,hi in run['training']),'wrong flight bounds')
        return run

    base,test = run_budget(0),run_budget(512)
    runs = [base]
    waits = test.get('defer_issue',[])
    manual = capture(binary,*args,waits)[2]
    plain = {k:v for k,v in test.items() if k not in
             ('predict_from','probe_every','refresh_budget','training','sample_at')}
    require(manual==plain,'manual replay differs')
    moves = list(decisions(test))
    probes = [t for t,_,_,a in moves if a=='refresh']
    first = probes[0] if probes else -1
    missed = 0
    for j,(t,_,_,action) in enumerate(moves):
        if action=='refresh':
            require(j+1<len(moves) and moves[j+1][-1]=='forced','lost forced grant')
            missed += (moves[j+1][0]-t)%2==0
    if probes:
        require([x for x in base['wire'] if x[0]<first]==
                [x for x in test['wire'] if x[0]<first],'earlier actions changed')
        require((first,'issue') in [(t,a) for t,_,_,a in decisions(base)],
                'wrong first difference')
    else:
        require({k:v for k,v in test.items() if k!='refresh_budget'}==base,'silent divergence')

    # Change one intervention at a time. Once a budget is spent the
    # remainder uses the same Range rule on the resulting observations.
    for k,t in enumerate(probes,1):
        limited = run_budget(k)
        previous = runs[-1]
        require([s for s,_,_,a in decisions(limited) if a=='refresh']==probes[:k],
                'budget changed an earlier intervention')
        require([x for x in previous['wire'] if x[0]<t]==
                [x for x in limited['wire'] if x[0]<t],'prefix mismatch')
        require((t,'issue') in [(s,a) for s,_,_,a in decisions(previous)],
                'budget did not change an issue')
        require(limited['c']==previous['c'],'arithmetic changed')
        runs.append(limited)
    require({k:v for k,v in runs[-1].items() if k!='refresh_budget'}==
            {k:v for k,v in test.items() if k!='refresh_budget'},'last budget differs')

    def delay(run):
        if first<0:
            return -1
        return next((t-first for t,i,_,_ in run['training']
                     if i>first and i%2!=first%2),-1)

    row = [index,n,pair,flips,mask,cut,guard,bits,int(rotate),
           base['stats']['cycles'],test['stats']['cycles'],len(probes),missed,
           first,delay(base),delay(test),runs[min(1,len(probes))]['stats']['cycles']]
    return row,runs,test


def outputs(binary):
    stream = io.StringIO()
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow(HEADER)
    detail = io.StringIO()
    costs = csv.writer(detail,lineterminator='\n')
    costs.writerow(['id','budget','clock','before','after','delta'])
    for i in range(len(CASES)):
        row,runs,test = compare(binary,i)
        clocks = [t for t,_,_,a in decisions(test) if a=='refresh']
        for k,t in enumerate(clocks,1):
            x,y = (r['stats']['cycles'] for r in runs[k-1:k+1])
            costs.writerow([i,k,t,x,y,y-x])
        writer.writerow(row)
    yield 'refresh.csv',stream.getvalue()
    yield 'interventions.csv',detail.getvalue()
    yield '../refresh.html',render(stream.getvalue(),detail.getvalue())


def render(summary,detail):
    rows = list(csv.reader(io.StringIO(summary)))[1:]
    changes = [list(map(int,row)) for row in list(csv.reader(io.StringIO(detail)))[1:]]
    payload = json.dumps([rows,changes],separators=(',',':'))
    return (HERE/'refresh.template').read_text().replace('REFRESH_DATA',payload)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--capture',type=int,metavar='ID')
    opts = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    if opts.capture is not None:
        if not 0<=opts.capture<len(CASES):
            parser.error('unknown workload')
        row,runs,test = compare(binary,opts.capture)
        print(json.dumps(dict(metrics=dict(zip(HEADER,row)),by_budget=runs,refresh=test)))
    else:
        for name,content in outputs(binary):
            if opts.check:
                require((HERE/name).read_bytes()==content.encode(),name+' differs')
                print('Verified',name)
            else:
                (HERE/name).write_bytes(content.encode())
