"""How much can advance notice of response backpressure buy?"""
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
from examples.launch_study import capture
from examples.rom_study import FIELDS, measure
from verify.edges import require
from verify.launch import Job, plan
from verify.preview import greedy, solve

SHAPES = [(4,0,2,0,True),(4,4,4,0,False),(8,0,4,0,True),(8,6,3,1,False)]
FLIGHTS = [((1,4),(4,1)),((2,6,1),(2,1,6)),((4,1,2),(4,1,4)),
           ((1,2,6),(1,2,1)),((2,4),(2,1))]
MASKS = [('1','10'),('1100','0011'),('1','11100'),('1','111100'),
         ('1','111110000'),('1','1111110000')]
GRID = list(product(SHAPES,FLIGHTS,MASKS))
LEADS = (0,1,2,3,4,5,6,7,None)
HEADER = 'id terms reset guard bits rotate flight_a flight_b ready_a ready_b'.split()
HEADER += ['lead_'+str(k) for k in LEADS[:-1]]+['full']


def worlds(index):
    require(type(index) is int and 0<=index<len(GRID),'unknown family')
    (n,cut,g,b,r),pair,masks = GRID[index]
    start = 1+n//2+cut
    # A reset interrupts the first read. The old reply drains one clock later.
    history = ((0,cut+1),) if cut else ()
    jobs = []
    for flight,mask in product(pair,masks):
        table = tuple(1 if t<start else flight[(t-start)%len(flight)] for t in range(64))
        ready = ''.join('1' if t<=start else mask[(t-start-1)%len(mask)] for t in range(64))
        jobs.append(Job(start,n,table,ready,g,b,r,history))
    return jobs


def certificate(jobs,runs,lead):
    """Rebuild the decision table using only pins and C++ issue records."""
    table = {}
    for job,run in zip(jobs,runs,strict=True):
        offers = {t:slot for t,act,_,slot,*_ in run['wire'] if act in ('take','hold')}
        actions = {t:a for t,*_,a in run['issue_audit'] if a in ('issue','defer')}
        history = []
        for t in range(job.begin,max(actions)+1):
            width = len(job.ready)-1 if lead is None else lead
            bits = ''.join(job.ready[u%len(job.ready)] for u in range(t,t+width+1))
            history.append((bits,offers.get(t,-1)))
            key = tuple(history)
            action = actions.get(t,'blocked')
            require(table.setdefault(key,action)==action,'different actions on identical observations')
    # Each new prefix follows its parent in insertion order.
    ids = {():0}
    edges = []
    for path,action in table.items():
        bits,slot = path[-1]
        code = {'issue':'I','defer':'W','blocked':'B'}[action]
        edges.append(f'{ids[path[:-1]]} {slot} {bits} {code}')
        ids[path] = len(edges)
    return edges


def fixture(job,cut,lead,edges):
    header = [job.count,cut,job.guard,job.bits,int(job.rotate),
              63 if lead is None else lead,len(edges)]
    return '\n'.join([' '.join(map(str,header)),*edges,job.ready,
                      ' '.join(map(str,job.flight))])+'\n'


def execute(binary,job,cut,lead,edges):
    raw = fixture(job,cut,lead,edges)
    return json.loads(subprocess.check_output([binary],input=raw,text=True,timeout=15))


def study(binary,index,rom_rows=None):
    jobs = worlds(index)
    (n,cut,g,b,r),pair,masks = GRID[index]
    summary = [index,n,cut,g,b,int(r),*('-'.join(map(str,f)) for f in pair),*masks]
    cache = {}

    def check(i,waits):
        j = jobs[i]
        if (i,waits) not in cache:
            job,_,run = capture(binary,n,j.flight,j.ready,cut,g,b,r,waits)
            require(job==j,'incorrect reset history')
            cache[i,waits] = run
        return cache[i,waits]

    best = []
    for i,j in enumerate(jobs):
        end,waits,_ = plan(j,greedy(j))
        require(check(i,waits)['stats']['cycles']==end+3,'offline witness mismatch')
        best.append(end+3)
    records = []
    for lead in LEADS:
        loss,opt,paths = solve(jobs,lead)
        require([t+3 for t in opt]==best,'different optima')
        runs = [check(i,p) for i,p in enumerate(paths)]
        edges = certificate(jobs,runs,lead)
        for job,expected in zip(jobs,runs):
            observed = execute(binary.with_name('preview'),job,cut,lead,edges)
            require(observed==expected,'closed-loop divergence')
        if rom_rows is not None:
            rom_rows.append(measure(binary,index,jobs,cut,lead,edges,runs))
        size = len(edges)
        cycles = [run['stats']['cycles'] for run in runs]
        gaps = [x-y for x,y in zip(cycles,best)]
        require(min(gaps)>=0 and max(gaps)==loss,'wrong policy cost')
        require(not records or loss<=summary[-1],'more information increased worst loss')
        summary.append(loss)
        records.append(dict(lead=lead,loss=loss,nodes=size,cycles=cycles,waits=paths))
    require(summary[-2]==summary[-1],'seven clocks must identify both masks')
    return summary,dict(best=best,policies=records)


def outputs(binary):
    buf = io.StringIO()
    writer = csv.writer(buf,lineterminator='\n')
    writer.writerow(HEADER)
    data = []
    rom_rows = [FIELDS]
    for index in range(len(GRID)):
        row,detail = study(binary,index,rom_rows)
        writer.writerow(row)
        data.append([row,detail])
    yield 'preview.csv',buf.getvalue()
    packed = io.StringIO()
    csv.writer(packed,lineterminator='\n').writerows(rom_rows)
    yield 'policy_rom.csv',packed.getvalue()
    yield '../preview.html',(HERE/'preview.template').read_text().replace(
        'PREVIEW_DATA',json.dumps(data,separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    arg = parser.add_mutually_exclusive_group()
    arg.add_argument('--check',action='store_true')
    arg.add_argument('--capture',type=int,metavar='FAMILY')
    opts = parser.parse_args()
    exe = ROOT/'build/arrayscope'
    if opts.capture is not None:
        if not 0<=opts.capture<len(GRID):
            parser.error('unknown family')
        rows = []
        row,detail = study(exe,opts.capture,rows)
        detail['rom'] = [dict(zip(FIELDS,x)) for x in rows]
        print(json.dumps(dict(summary=dict(zip(HEADER,row)),**detail)))
    else:
        for name,text in outputs(exe):
            if opts.check:
                require((HERE/name).read_bytes()==text.encode(),name+' differs')
                print('Verified',name)
            else:
                (HERE/name).write_bytes(text.encode())
