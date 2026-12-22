"""Reconstruct service intervals and replay every predicted wait."""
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
from examples.offer_study import GRID, study
from examples.range_cases import extra
from verify.edges import require
from verify.prediction import decisions

CASES = GRID + [(case,'-'.join(map(str,case[1])),0) for case in extra()]
HEADER = ('id,set,terms,flight,flip,ready,reset,guard,bits,rotate,'
          'immediate,accept,offer,clear,offline,range,exact,width_sum,waits').split(',')


def compare(binary,index):
    args,_,_ = CASES[index]
    n,flight,mask,cut,guard,bits,rotate = args
    row,_,runs = study(binary,index,CASES)
    _,terms,run = capture(binary,*args,predict=(cut+1,0),sample='range')
    require(run['sample_at']=='range' and run['probe_every']==0 and
            run['predict_from']==cut+1,'wrong mode')
    waits = run.get('defer_issue',[])
    manual = capture(binary,*args,waits)[2]
    require(manual=={k:v for k,v in run.items()
                     if k not in ('sample_at','training','predict_from','probe_every')},
            'manual replay differs')
    require(run['trace'][:cut+1]==runs['immediate']['trace'][:cut+1],'changed reset prefix')
    first = {}
    for t,event in enumerate(run['trace']):
        if 'response' in event:
            first.setdefault(event['response']['issued'],t)
    samples = {i:(t,lo,hi) for t,i,lo,hi in run['training']}
    records = []
    for i,t,c,_ in terms:
        edge,lo,hi = samples[i]
        actual = flight[i%len(flight)]
        require(edge==t and 1<=lo<=actual<=hi<=64 and i+hi<=first[i]<=t<=c,
                'invalid interval')
        records.append([i,first[i],t,lo,hi,actual])
    require(len(samples)==len(run['training'])==n,'missing samples')
    widths = [r[4]-r[3] for r in records]
    cycles = run['stats']['cycles']
    require(cycles>=row[14],'beat oracle')
    if len(set(flight))==1:
        require(not waits and cycles==row[10],'constant flight regression')
    if index>=len(GRID):
        row[1]='extra'
    return row[:15]+[cycles,widths.count(0),sum(widths),len(waits)],records,list(decisions(run)),run


def continuation(job,wait):
    """Force grants before 23 and one decision at 23. Search all later actions."""
    from verify.launch import initial, choices
    frontier = {initial(job):()}
    for tick in range(job.begin,job.begin+512):
        following = {}
        for state,path in frontier.items():
            steps = choices(job,tick,state)
            if tick==23:
                require(len(steps)==2,'expected a choice at 23')
            for skip,nxt in enumerate(steps):
                if tick<=23 and skip!=int(tick==23 and wait):
                    continue
                holds = path+(tick,) if skip else path
                if nxt[0]==job.count and not nxt[1]:
                    return tick+3,holds
                if nxt not in following or len(holds)<len(following[nxt]):
                    following[nxt] = holds
        frontier = following
    raise ValueError('no continuation in horizon')


def fork(binary):
    records = []
    prefix = None
    for index in (444,445):
        args = CASES[index][0]
        job,_,run = capture(binary,*args,predict=(1,0),sample='range')
        observed = [[x for x in run[k] if x[0]<=23] for k in
                    ('wire','training','issue_audit')]
        require(run['defer_issue'][0]==23 and (prefix is None or observed==prefix),
                'different observations')
        prefix = observed
        alternatives = []
        for wait in (False,True):
            clocks,holds = continuation(job,wait)
            replay = capture(binary,*args,holds)[2]
            require(replay['stats']['cycles']==clocks and
                    [e for e in replay['wire'] if e[0]<23]==prefix[0][:-1] and
                    (23 in holds)==wait,'branch replay mismatch')
            alternatives.append([clocks,holds])
        records.append(alternatives)
    return records


DEMOS = (444,445,404,262,684,866,924)


def render(summaries,branches):
    stream = io.StringIO()
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow(HEADER)
    data = {}
    for row,records,events in summaries:
        writer.writerow(row)
        if row[0] in DEMOS:
            data[row[0]] = [row,records,events]
    yield 'range.csv',stream.getvalue()
    payload = json.dumps([branches,data],separators=(',',':'))
    yield '../range.html',(HERE/'range.template').read_text().replace('RANGE_DATA',payload)


def outputs(binary):
    return render((compare(binary,i)[:3] for i in range(len(CASES))),fork(binary))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--capture',type=int)
    group.add_argument('--fork',action='store_true')
    opts = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    if opts.capture is not None:
        if opts.capture not in range(len(CASES)):
            parser.error('invalid workload index')
        print(json.dumps(compare(binary,opts.capture)[3]))
    elif opts.fork:
        print(json.dumps(fork(binary)))
    else:
        for name,content in outputs(binary):
            if opts.check:
                require((HERE/name).read_bytes()==content.encode(),name+' differs')
                print('Verified',name)
            else:
                (HERE/name).write_bytes(content.encode())
