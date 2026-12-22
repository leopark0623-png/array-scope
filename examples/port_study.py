"""Check timed C++ ROM decisions against a history tree and a queue model."""
import argparse
from collections import deque
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.directory_study import records,paths
from examples.launch_study import capture
from examples.preview_study import certificate,worlds,GRID,LEADS
from examples.rom_study import fixture
from verify.edges import require
from verify.launch import initial,choices
from verify.policy_rom import compile_rom
from verify.preview import observe

SAMPLES = ((15,6),(15,63),(17,3),(14,0),(101,3),(15,0))
MODES = ('demand','early')
HEADER = ['family','lead','immediate','zero']
for mode in MODES:
    HEADER.extend(mode+'_'+x for x in 'cycles reads loads holds waits misses changes'.split())
HEADER.extend(['early_wins','ties','early_losses'])


def layout(tree,lead):
    """Map each history to a queue of distinct reads using bit positions."""
    order = [()]
    for parent in order:
        order.extend(p for p in tree if p[:-1]==parent)
    n = len(tree)
    width = n.bit_length()
    header = max(0,n-1)*width
    result = {}
    for s,path in enumerate(order):
        bits = set()
        for i in (s-1,s):
            if 0<=i<n-1:
                bits.update(range(i*width,(i+1)*width))
        for i,child in enumerate(order[1:]):
            if child[:-1]==path:
                start = header+i*(lead+5)
                bits.update(range(start,start+lead+5))
        result[path] = s,sorted({b//32 for b in bits})
    return result


def predict(tree,job,lead,early):
    """Predict requests, pins, deferred issues and retirement before C++ runs."""
    table = layout(tree,lead)
    state = initial(job)
    history = ()
    source,words = table[history]
    todo = deque(words)
    bypass = False
    log,holds = [],[]
    changes = 0
    first = None
    for t in range(job.begin,job.begin+1024):
        successors = choices(job,t,state)
        defer = False
        if state[0]<job.count:
            slot = observe(job,t,state)[1]
            bits = ''.join(job.ready[u%64] for u in range(t,t+lead+1))
            eligible = len(successors)==2
            pins = slot,bits,eligible
            old = source
            address = -1
            if bypass:
                event = 'G'
            elif todo:
                if first is None:
                    first = pins
                event = 'L'
                address = todo.popleft()
            else:
                changes += int(first is not None and first!=pins)
                first = None
                child = history+((slot,bits),)
                if child not in tree or (tree[child]=='B')==eligible:
                    event = 'M'
                    bypass = True
                else:
                    history = child
                    event = tree[child]
                    source,words = table[child]
                    todo = deque(words)
                    if early and todo:
                        address = todo.popleft()
            log.append([old,address,event,slot,int(eligible)])
            defer = eligible and event in ('L','W')
            if defer:
                holds.append(t)
        state = successors[int(defer)]
        if state[0]==job.count and not state[1]:
            return log,tuple(holds),t+3,changes
    raise ValueError('timing reference exhausted')


def check(binary,job,cut,lead,blob,tree,early,cache):
    expected,holds,cycles,changes = predict(tree,job,lead,early)
    raw = fixture(job,cut,lead,blob)
    run = json.loads(subprocess.check_output([binary.with_name('preview'),'--'+MODES[early]],
                                             input=raw,text=True,timeout=15))
    log = run.pop('port')
    require(log==expected and cycles==run['stats']['cycles'],'port trace or retirement mismatch')
    require(run==replay(binary,job,cut,holds,cache),'manual defer replay differs')
    launches = [[t,job.due(t)] for t,act,*_ in run['wire'] if t>=job.begin and act=='issue']
    require(launches==[[job.begin+i,job.due(job.begin+i)] for i,(_,_,e,_,ok)
                       in enumerate(log) if ok and e not in ('L','W')],'wrong grants')
    return dict(log=log,cycles=cycles,changes=changes,launches=launches)


def replay(binary,j,cut,holds,cache):
    key = j,tuple(holds)
    if key not in cache:
        cache[key] = capture(binary,j.count,j.flight,j.ready,cut,j.guard,j.bits,j.rotate,holds)[2]
    return cache[key]


def family(binary,data,index):
    jobs = worlds(index)
    cut = GRID[index][0][1]
    cache = {}
    row,detail = data[index]
    require(row[0]==index,'family mismatch')
    base = [replay(binary,j,cut,(),cache)['stats']['cycles'] for j in jobs]
    for lead,p in zip(LEADS,detail['policies'],strict=True):
        require(p['lead']==lead,'lead mismatch')
        runs = [replay(binary,j,cut,w,cache) for j,w in zip(jobs,p['waits'],strict=True)]
        require([r['stats']['cycles'] for r in runs]==p['cycles'],'witness changed')
        edges = certificate(jobs,runs,lead)
        k = 63 if lead is None else lead
        tree = paths(edges)
        blob = compile_rom(edges,k,'pruned',indexed=True)[0]
        traces = [dict(begin=j.begin,ready=j.ready,immediate=b,zero=c)
                  for j,b,c in zip(jobs,base,p['cycles'],strict=True)]
        result = [index,k,sum(base),sum(p['cycles'])]
        for early,mode in enumerate(MODES):
            for j,d in zip(jobs,traces,strict=True):
                d[mode] = check(binary,j,cut,k,blob,tree,early,cache)
            calls = [entry for d in traces for entry in d[mode]['log']]
            result.extend([sum(d[mode]['cycles'] for d in traces),
                           sum(a>=0 for _,a,*_ in calls),
                           sum(e=='L' for _,_,e,*_ in calls),
                           sum(e=='L' and ok for _,_,e,_,ok in calls),
                           sum(e=='W' for _,_,e,*_ in calls),
                           sum(e=='M' for _,_,e,*_ in calls),
                           sum(d[mode]['changes'] for d in traces)])
        diff = [d['early']['cycles']-d['demand']['cycles'] for d in traces]
        result.extend([sum(v<0 for v in diff),diff.count(0),sum(v>0 for v in diff)])
        yield result,traces


def outputs(binary,page):
    data = records(page)
    buf = io.StringIO()
    writer = csv.writer(buf,lineterminator='\n')
    writer.writerow(HEADER)
    samples = []
    for i in range(len(GRID)):
        for row,traces in family(binary,data,i):
            writer.writerow(row)
            if (i,row[1]) in SAMPLES:
                samples.append([row,traces])
    samples.sort(key=lambda x: SAMPLES.index(tuple(x[0][:2])))
    page = (HERE/'port.template').read_text()
    yield '../port.html',page.replace('@DATA@',json.dumps(samples,separators=(',',':')))
    yield 'port.csv',buf.getvalue()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--capture',type=int,choices=range(len(GRID)),metavar='FAMILY')
    args = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    page = (ROOT/'preview.html').read_text()
    if args.capture is not None:
        print(json.dumps([dict(summary=dict(zip(HEADER,row)),traces=detail)
                          for row,detail in family(binary,records(page),args.capture)]))
    else:
        for name,text in outputs(binary,page):
            if args.check:
                require((HERE/name).read_bytes()==text.encode(),name+' differs')
                print('Verified',name)
            else:
                (HERE/name).write_bytes(text.encode())
