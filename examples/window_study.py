"""Train on the original four jobs, freeze both decisions, then rotate latency."""
import argparse
import csv
from dataclasses import replace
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
from examples.port_study import check,fixture,replay,layout
from examples.preview_study import certificate,worlds,GRID
from verify.edges import require
from verify.issue_window import train
from verify.launch import choices,initial
from verify.policy_rom import compile_rom
from verify.preview import observe

SAMPLES = (11,6,42,14,103)
HEADER = ('family split world immediate indexed exit warm_word warm_cycles '
          'cold_word cold_cycles delta delay_word delay_cycles').split()


def shifted(index):
    """Exclude a rotation if it merely exchanges the two training flights."""
    jobs = worlds(index)
    pair = GRID[index][1]
    out = []
    for j,pattern in zip(jobs,(pair[0],pair[0],pair[1],pair[1]),strict=True):
        f = tuple(1 if t<j.begin else pattern[(t-j.begin+1)%len(pattern)] for t in range(64))
        if any(q.flight==f for q in jobs):
            return []
        out.append(replace(j,flight=f))
    return out


def predict(job,word,cold=True):
    """Read the action as a set of (time, offer, READY) triples."""
    active = word is not None
    keys = [(row,s,r) for row in range(5) for s in (-1,0,1) for r in (0,1)]
    waits = {key for key,b in zip(keys,format(word or 0,'030b')[::-1],strict=True) if b=='1'}
    state = initial(job)
    log,holds = [],[]
    for t in range(job.begin,job.begin+192):
        options = choices(job,t,state)
        ok = len(options)==2
        defer = False
        if state[0]<job.count:
            ready,slot = observe(job,t,state)
            row = t-job.begin-int(cold)
            if not active or row>=5:
                row,event = -2,'G'
            elif row<0:
                event = 'L'
            elif not ok:
                event = 'B'
            else:
                event = 'W' if (row,slot,int(ready)) in waits else 'I'
            log.append([row,slot,int(ready),int(ok),event])
            defer = ok and event in ('W','L')
            if defer:
                holds.append(t)
        state = options[int(defer)]
        if state[0]==job.count and not state[1]:
            return log,holds,t+3
    raise ValueError('window prediction exhausted')


def execute(binary,j,cut,word,cache):
    expected,holds,cycles = predict(j,word)
    raw = fixture(j,cut,0,(word or 0).to_bytes(4,'big'))
    flag = '--bypass' if word is None else '--window'
    run = json.loads(subprocess.check_output([binary.with_name('preview'),flag],
                                             input=raw,text=True,timeout=15))
    log = run.pop('window')
    require(log==expected and run['stats']['cycles']==cycles,'wrong window timing')
    require(run==replay(binary,j,cut,holds,cache),'window replay mismatch')
    return dict(log=log,holds=holds,cycles=cycles)


def reason(tree,j,log):
    names = {s:p for p,(s,_) in layout(tree,0).items()}
    for i,(s,_,e,slot,_) in enumerate(log):
        if e=='M':
            parent = names[s]
            if not any(p[:-1]==parent for p in tree):
                return 'leaf'
            key = parent+((slot,j.ready[(j.begin+i)%64]),)
            return 'eligibility' if key in tree else 'key'
    return 'finished'


def transfers(binary,j,cut,holds):
    _,events,_ = capture(binary,j.count,j.flight,j.ready,cut,j.guard,j.bits,j.rotate,holds)
    return [[s,j.due(s),t,c] for s,t,c,_ in events]


def family(binary,data,index):
    jobs = worlds(index)
    cut = GRID[index][0][1]
    cache = {}
    # Compile the earlier zero-lookahead indexed policy on original inputs only.
    row,detail = data[index]
    p = detail['policies'][0]
    require(row[0]==index and p['lead']==0,'bad baseline')
    runs = [replay(binary,j,cut,w,cache) for j,w in zip(jobs,p['waits'],strict=True)]
    require([x['stats']['cycles'] for x in runs]==p['cycles'],'baseline changed')
    edges = certificate(jobs,runs,0)
    blob = compile_rom(edges,0,'pruned',indexed=True)[0]
    tree = paths(edges)
    delays = [predict(j,0)[2]-predict(j,None)[2] for j in jobs]
    delay = 0 if max(delays)<=0 and min(delays)<0 else None
    warm,ideal = train(jobs,False)
    cold,trained = train(jobs,True)
    require(tuple(predict(j,warm,False)[2] for j in jobs)==ideal,'warm training drift')

    def code(word):
        return 'off' if word is None else f'{word:08x}'

    for split,group in [('train',jobs),('shift',shifted(index))]:
        for w,j in enumerate(group):
            immediate = replay(binary,j,cut,(),cache)['stats']['cycles']
            indexed = check(binary,j,cut,0,blob,tree,True,cache)
            why = reason(tree,j,indexed['log'])
            a,b,c = [execute(binary,j,cut,word,cache) for word in (warm,cold,delay)]
            if split=='train':
                require(b['cycles']==trained[w]<=immediate,'training loss')
            values = [index,split,w,immediate,indexed['cycles'],why,code(warm),a['cycles'],
                      code(cold),b['cycles'],b['cycles']-immediate,code(delay),c['cycles']]
            details = dict(begin=j.begin,flight=j.flight,ready=j.ready,warm=a,cold=b,
                           delay=c,indexed=indexed)
            if index in SAMPLES:
                details['events'] = [transfers(binary,j,cut,h) for h in ([],[j.begin],b['holds'])]
            yield values,details


def outputs(binary,page):
    data = records(page)
    buf = io.StringIO()
    writer = csv.writer(buf,lineterminator='\n')
    writer.writerow(HEADER)
    samples = {}
    for i in range(len(GRID)):
        for row,d in family(binary,data,i):
            writer.writerow(row)
            if i in SAMPLES:
                samples.setdefault(i,[]).append(dict(summary=dict(zip(HEADER,row)),
                                                     begin=d['begin'],ready=d['ready'],
                                                     log=d['cold']['log'],events=d['events']))
    page = (HERE/'issue_window.template').read_text()
    yield '../issue_window.html',page.replace('@DATA@',json.dumps(samples,separators=(',',':')))
    yield 'issue_window.csv',buf.getvalue()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--capture',type=int,choices=range(len(GRID)),metavar='FAMILY')
    args = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    page = (ROOT/'preview.html').read_text()
    if args.capture is not None:
        print(json.dumps([dict(summary=dict(zip(HEADER,row)),**detail)
                          for row,detail in family(binary,records(page),args.capture)]))
    else:
        for name,text in outputs(binary,page):
            if args.check:
                require((HERE/name).read_bytes()==text.encode(),name+' differs')
                print('Verified',name)
            else:
                (HERE/name).write_bytes(text.encode())
