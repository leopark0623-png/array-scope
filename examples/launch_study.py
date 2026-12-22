"""Reproduce issue deferral schedules on the C++ wire interface."""
import argparse
import csv
import io
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.guard_study import A,B,args
from verify import recycle,residency,stores,wire
from verify.edges import require
from verify.launch import Job,bounds,plan

FLIGHTS = ((1,4),(4,1),(2,6,1),(1,1))
MASKS = ('1','10','1100')
CUTS = (0,8,10)
FIELDS = ('flight','ready','reset','guard','bits','rotate','prior','flushed',
          'greedy','bound','optimal','holds','visited')


def stimulus(n,flight,mask,cut,guard,bits,rotate,holds=()):
    require(n in (4,8,32) and (cut==0 or 1+n//2<cut<1+n//2+n),'bad shape or reset')
    raw = ''.join(f'1 {n} 1\n'+' '.join(map(str,[A[0]+j,*A[1:n]]))+'\n'+
                  '\n'.join(map(str,B[:n]))+'\n' for j in range(3 if cut else 2))
    flags = args(guard,bits,flight,mask)
    if cut:
        flags[flags.index('--reset-list')+1] = f'0,{cut}'
    flags.extend(['--rotate-slots',str(int(rotate)),'--audit-issue','1'])
    if holds:
        flags.extend(['--defer-issue',','.join(map(str,holds))])
    return raw,flags


def capture(binary,n,flight,mask,cut,guard,bits,rotate,holds=(),*,predict=None,sample=None,max_age=None,refresh_budget=0):
    raw,flags = stimulus(n,flight,mask,cut,guard,bits,rotate,holds)
    if predict is not None:
        flags.extend(['--predict-from',str(predict[0]),'--probe-every',str(predict[1])])
    if refresh_budget:
        flags.extend(['--refresh-budget',str(refresh_budget)])
    if max_age is not None:
        flags.extend(['--max-age',str(max_age)])
    if sample is not None:
        flags.extend(['--sample-at',sample])
    run = json.loads(subprocess.check_output([binary,*flags],input=raw,text=True,timeout=15))
    jobs = stores.jobs_from(raw,3 if cut else 2)
    wire.check(run)
    recycle.check(run)
    require(not residency.check(run,jobs)['mismatches'],'operand mismatch')
    audit = stores.audit(run,jobs)
    require(not any(audit[k] for k in ('first_store','visible_errors','snapshot_drift')),
            'store mismatch')
    expected = sum(x*y for x,y in zip(A[:n],B[:n]))+(len(jobs)-1)*B[0]
    require(run['c']==[[expected]] and (predict is not None or run.get('defer_issue',[])==list(holds)),'bad result or replay')
    # Track each reservation until transfer. A flushed, buffered reply has
    # already transferred and keeps its deadline even though it never collects.
    slots,ends,collects = {},{},{}
    for t,act,_,s,_,_ in run['wire']:
        if act=='issue':
            slots[t] = s
    for t,event in enumerate(run['trace']):
        for kind in ('response','stale'):
            if kind in event and event[kind]['ready']:
                ends[event[kind]['issued']] = t
        if 'collect' in event:
            collects[event['collect']] = t
    prior = tuple((s,ends[i]) for i,s in slots.items() if i<cut)
    job = Job(cut+1+n//2,n,flight,mask,guard,bits,rotate,prior)
    records = [(i,ends[i],collects[i],s) for i,s in slots.items() if i>cut]
    require(len(records)==n and records[-1][2]+3==run['stats']['cycles'],'bad timing')
    actual = [list(col) for col in zip(*records)]
    actual[1].sort()
    for lower,observed in zip(bounds(job),actual):
        require(all(x<=y for x,y in zip(lower,observed)),'invalid lower edge')
    return job,records,run


def solve(binary,n,flight,mask,cut,guard,bits,rotate):
    case = (n,flight,mask,cut,guard,bits,rotate)
    job,a,base = capture(binary,*case)
    last,holds,visited = plan(job,a[-1][2])
    other,b,replay = capture(binary,*case,holds)
    require(job==other and base['trace'][:job.begin]==replay['trace'][:job.begin],
            'prefix changed')
    require(b[-1][2]==last,'optimal replay failed')
    row = ['-'.join(map(str,flight)),mask,cut,guard,bits,int(rotate),len(job.history),
           len(base['return_path']['flushed']),a[-1][2]+3,bounds(job)[2][-1]+3,last+3,
           ' '.join(map(str,holds)),visited]
    return row,a,b


def grid(binary):
    for case in product(FLIGHTS,MASKS,CUTS,(2,4,7),(0,1),(False,True)):
        yield solve(binary,8,*case)


def outputs(binary):
    data = list(grid(binary))
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(FIELDS)
    writer.writerows(row for row,_,_ in data)
    yield 'launch.csv',out.getvalue()
    data.append(solve(binary,32,(1,4),'1',0,2,0,True))
    yield '../launch.html',(HERE/'launch.template').read_text().replace(
        'LAUNCH_DATA',json.dumps(data,separators=(',',':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--capture',nargs=2,metavar=('CASE','MODE'))
    opts = parser.parse_args()
    exe = ROOT/'build/arrayscope'
    if opts.capture:
        try:
            index,policy = opts.capture
            if policy not in ('greedy','best'):
                raise ValueError('choose greedy or best')
            cases = list(product(FLIGHTS,MASKS,CUTS,(2,4,7),(0,1),(False,True)))
            cases.append(((1,4),'1',0,2,0,True))
            index = int(index)
            require(0<=index<len(cases),'case must be in 0..432')
            case = (32 if index==432 else 8,*cases[index])
            row,_,_ = solve(exe,*case)
            holds = tuple(map(int,row[11].split())) if policy=='best' else ()
            print(json.dumps(capture(exe,*case,holds)[2]))
        except ValueError as err:
            parser.error(str(err))
    else:
        for name,content in outputs(exe):
            path = HERE/name
            if opts.check:
                require(path.read_bytes()==content.encode(),f'{name} differs')
                print('Verified',name)
            else:
                path.write_bytes(content.encode())
