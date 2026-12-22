"""Locate the exact decisions that increase best reachable completion time."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.range_study import CASES
from examples.age_cases import changes
from examples.launch_study import capture
from verify.regret import attribute
from verify.prediction import decisions
from verify.edges import require

GRID = CASES + list(changes())
MODES = {'range':(0,None),'expire':(0,8),'probe':(4,None)}
HEADER = ['id','terms','flight','flip','ready','reset','guard','bits','rotate','offline']
for mode in MODES:
    HEADER.extend(mode+'_'+k for k in ('cycles','issue','forced','defer','probe','losses','first','old'))


def replay(binary,index,mode):
    args = GRID[index][0]
    probe,limit = MODES[mode]
    return capture(binary,*args,predict=(args[3]+1,probe),sample='range',max_age=limit)


def study(binary,index):
    args,pattern,flip = GRID[index]
    n,_,ready,cut,guard,bits,rotate = args
    row = [index,n,pattern,flip,ready,cut,guard,bits,int(rotate)]
    cases = {}
    checked = {}

    def manual(waits):
        if waits not in checked:
            checked[waits] = capture(binary,*args,waits)[2]
        return checked[waits]

    for mode,(probe,limit) in MODES.items():
        job,terms,run = replay(binary,index,mode)
        require(run.get('max_age')==limit and run['probe_every']==probe and
                run['predict_from']==cut+1 and run['sample_at']=='range','wrong policy')
        waits = tuple(run.get('defer_issue',[]))
        plain = {k:v for k,v in run.items() if k not in
                 ('predict_from','probe_every','max_age','sample_at','training')}
        require(manual(waits)==plain,'manual playback differs')
        optimum,steps = attribute(job,terms[-1][2],waits)
        if not cases:
            row.append(optimum+3)
        require(row[9]==optimum+3,'different minima')
        moves = list(decisions(run))
        require([s[0] for s in steps]==[m[0] for m in moves],'different eligible clocks')
        loss = dict.fromkeys(('issue','forced','defer','probe'),0)
        records = []
        first = -1
        count = old = 0
        for (t,before,after,left,right),(_,low,high,action) in zip(steps,moves):
            # Age from launch of the most recently transferred sample per parity.
            ages = [-1,-1]
            for accepted,i,*_ in run['training']:
                if accepted<=t:
                    ages[i%2] = t-i
            if min(ages)>=0 and max(ages)>8:
                old += 1
            if after>before:
                if first<0:
                    first = t
                count += 1
                loss[action] += after-before
                require((t in left)!=(t in right),'unchanged decision')
                for path,end in ((left,before),(right,after)):
                    witness = manual(path)
                    require(witness['stats']['cycles']==end+3,'unattainable completion')
                    require([e for e in witness['wire'] if e[0]<t]==
                            [e for e in run['wire'] if e[0]<t],'earlier history changed')
            records.append([t,action,low,high,ages[t%2],ages[1-t%2],
                            before+3,after+3,left,right])
        cycles = run['stats']['cycles']
        require(cycles-row[9]==sum(loss.values()),'incomplete attribution')
        row.extend([cycles,*loss.values(),count,first,old])
        cases[mode] = records
    return row,cases


def witness(binary,index,mode,tick):
    row,policies = study(binary,index)
    for t,action,_,_,_,_,x,y,left,right in policies[mode]:
        if t==tick and x<y:
            return dict(index=index,policy=mode,edge=t,action=action,
                        optimum=row[9],observed=row[10+8*list(MODES).index(mode)],
                        before=capture(binary,*GRID[index][0],left)[2],
                        after=capture(binary,*GRID[index][0],right)[2])
    raise ValueError('choose a decision that increases completion time')


DEMOS = (445,470,492,496,456,262,924,936)


def render(summaries):
    stream = io.StringIO()
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow(HEADER)
    data = {}
    for row,policies in summaries:
        writer.writerow(row)
        if row[0] in DEMOS:
            data[row[0]] = [row,policies]
    yield 'regret.csv',stream.getvalue()
    payload = json.dumps(data,separators=(',',':'))
    yield '../regret.html',(HERE/'regret.template').read_text().replace('REGRET_DATA',payload)


def outputs(binary):
    return render(study(binary,i) for i in range(len(GRID)))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--witness',nargs=3,metavar=('ID','MODE','CLOCK'))
    opts = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    if opts.witness:
        key,mode,tick = opts.witness
        if key not in map(str,range(len(GRID))) or mode not in MODES or not tick.isdecimal():
            parser.error('expected 0..983, range/expire/probe and a clock')
        try:
            output = witness(binary,int(key),mode,int(tick))
        except ValueError as error:
            parser.error(str(error))
        print(json.dumps(output))
    else:
        for name,content in outputs(binary):
            if opts.check:
                require((HERE/name).read_bytes()==content.encode(),name+' differs')
                print('Verified',name)
            else:
                (HERE/name).write_bytes(content.encode())
