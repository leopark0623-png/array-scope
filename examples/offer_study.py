"""Separate offered, queued and held time using three causal sampling rules."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.launch_study import capture
from examples.offer_cases import holdout
from examples.predict_study import CASES
from verify.edges import require
from verify.launch import plan
from verify.prediction import decisions

GRID = CASES + [(case,'-'.join(map(str,case[1])),0) for case in holdout()]
MODES = ('accept','offer','clear')
HEADER = ['id','set','terms','flight','flip','ready','reset','guard','bits','rotate',
          'immediate',*MODES,'offline']
for mode in MODES:
    HEADER.extend(mode+'_'+key for key in ('queued','held','skipped','wrong','waits'))


def histories(run,terms,flight,mode):
    # Reconstruct the first offer independently from the full-identity trace.
    # Only this post-run diagnostic has access to the configured flight.
    first = {}
    for t,event in enumerate(run['trace']):
        if 'response' in event:
            first.setdefault(event['response']['issued'],t)
    audit = {i:(t,age) for t,i,age in run.get('training',[])}
    result = []
    for i,t,c,_ in terms:
        due = i+flight[i%len(flight)]
        f = first[i]
        require(i<due<=f<=t<=c,'invalid timing')
        if mode=='accept':
            age = min(t-i,7)
        else:
            edge,age = audit[i]
            require(edge==t,'early training')
        wrong = age!=0 and age!=min(7,due-i)
        require(mode!='clear' or not wrong,'queued sample escaped filter')
        result.append([i,due,f,t,c,age,int(wrong)])
    return result


def study(binary,index,grid=GRID):
    args,label,flip = grid[index]
    n,flight,ready,cut,guard,bits,rotate = args
    job,base,start = capture(binary,*args)
    end,holds,_ = plan(job,base[-1][2])
    runs = {'immediate':start}
    details = {}
    metrics = []
    for mode in MODES:
        other,terms,run = capture(binary,*args,predict=(cut+1,0),sample=mode)
        require(job==other and run['trace'][:job.begin]==start['trace'][:job.begin],
                'cancelled history changed')
        require(run.get('sample_at','accept')==mode and run['probe_every']==0
                and run['predict_from']==cut+1,'wrong controller')
        waits = run.get('defer_issue',[])
        manual = capture(binary,*args,waits)[2]
        clean = {k:v for k,v in run.items()
                 if k not in ('sample_at','training','predict_from','probe_every')}
        require(clean==manual,'playback mismatch')
        records = histories(run,terms,flight,mode)
        metrics.extend([sum(x[2]-x[1] for x in records),sum(x[3]-x[2] for x in records),
                        sum(x[5]==0 for x in records),sum(x[6] for x in records),len(waits)])
        details[mode] = [records,list(decisions(run))]
        runs[mode] = run
    other,terms,runs['offline'] = capture(binary,*args,holds)
    clocks = [r['stats']['cycles'] for r in runs.values()]
    require(other==job and clocks[-1]==end+3==min(clocks),'offline mismatch')
    row = [index,'original' if index<len(CASES) else 'holdout',n,label,flip,ready,
           cut,guard,bits,int(rotate),*clocks,*metrics]
    return row,details,runs


DEMOS = (404,444,465,256,525,634,720)


def discriminate(binary):
    """Vary only the flight time at phase six. Compare complete wire histories."""
    result = []
    for holds in ((),(5,)):
        histories_by_wire = {}
        visible = []
        for latency in range(1,65):
            flight = [1]*64
            flight[6] = latency
            _,terms,run = capture(binary,8,tuple(flight),'1100',0,7,0,False,holds)
            signature = json.dumps(run['wire'],separators=(',',':'))
            group = histories_by_wire.setdefault(signature,[])
            group.append(latency)
            issued = 0 if holds else 1
            i,t,c,_ = terms[issued]
            require(i==6,'phase six absent')
            f = next(e['cycle'] for e in run['trace'] if e.get('response',{}).get('issued')==6)
            events = [[tick,act,slot] for tick,act,_,slot,*_ in run['wire']
                      if 6<=tick<=10 and act in ('take','hold')]
            visible.append([latency,group[0],f,t,c,events])
        collisions = [g for g in histories_by_wire.values() if len(g)>1]
        require(collisions==([] if holds else [[1,2,3]]),'unexpected ambiguity')
        result.append(visible)
    return result


def outputs(binary):
    stream = io.StringIO()
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow(HEADER)
    data = {}
    for index in range(len(GRID)):
        row,details,_ = study(binary,index)
        writer.writerow(row)
        if index in DEMOS:
            data[index] = [row,details]
    yield 'offer.csv',stream.getvalue()
    trials = discriminate(binary)
    table = io.StringIO()
    writer = csv.writer(table,lineterminator='\n')
    writer.writerow(['defer5','flight6','wire_class','first','transfer','collect'])
    for skip,trial in enumerate(trials):
        for record in trial:
            writer.writerow([skip,*record[:5]])
    yield 'offer_trials.csv',table.getvalue()
    yield '../offer.html',(HERE/'offer.template').read_text().replace(
        'OFFER_DATA',json.dumps([data,trials],separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--capture',nargs=2,metavar=('ID','MODE'))
    opts = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    if opts.capture:
        key,name = opts.capture
        if key not in map(str,range(len(GRID))) or name not in HEADER[10:15]:
            parser.error('use 0..791 and immediate, accept, offer, clear or offline')
        print(json.dumps(study(binary,int(key))[2][name]))
    else:
        for name,content in outputs(binary):
            if opts.check:
                require((HERE/name).read_bytes()==content.encode(),name+' differs')
                print('Verified',name)
            else:
                (HERE/name).write_bytes(content.encode())
