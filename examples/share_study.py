"""Compare three pre-READY schedulers and a current-READY control."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.guarantee_study import Case, capture, panel, sources, stall_cap, table
from verify.edges import require
from verify.share import safe


def probes():
    for h in range(1,8):
        for g,x,y,t in product(range(1,h+2),range(1,h+1),range(1,h+1),range(1,h+2)):
            for phase,s,r in product(range(4),range(4),range(3)):
                yield g,h,x,y,s,r,t,phase


def sweep(binary):
    counts = [Counter() for _ in range(4)]
    cases = iter(probes())
    from itertools import islice
    while batch := list(islice(cases,8192)):
        raw = subprocess.check_output([binary.with_name('share')],
            input=''.join(' '.join(map(str,c))+'\n' for c in batch),text=True,timeout=30)
        for c,line in zip(batch,raw.splitlines(),strict=True):
            g,h,x,y,s,r,t,phase = c
            a,b = (x-g-t,h-g-t),(y-t,h-t)
            windows = ((a,b),(b,a),(a,),(b,))[phase]
            expected = safe(windows,s,r)
            require(line==str(int(expected)),f'unsafe borrowing decision {c}')
            counts[phase]['allow' if expected else 'deny'] += 1
    return counts


def policies(c):
    base = Case(2,c.delay,c.mask,c.first,c.second,'pool','double',20,1,11,1)
    early = replace(base,stalls=stall_cap(c.mask),resets=2,earliest=True)
    return base,early,replace(early,sharing='fill'),replace(early,sharing='greedy')


def frames(lines):
    rows = []
    events = []
    for line in lines:
        if line.startswith(('tick ','tail ','reset ')):
            edge,clock = line.split()
            require(int(clock)==len(rows),'clock gap')
            rows.append([edge,events])
            events = []
        elif not line.startswith('end '):
            events.append(line)
    require(not events,'unfinished edge')
    return rows


def comparison(binary):
    labels = ['current','early','fill','greedy']
    pairs = [(1,0),(2,0),(3,0),(2,1),(3,1),(3,2)]
    results = {key:Counter() for key in pairs}
    samples = {}
    rejected = 0
    jobs = (v for c in panel() if c.tags==2 for v in policies(c))
    runs = iter(capture(binary,jobs))
    for ref in runs:
        group = [ref,next(runs),next(runs),next(runs)]
        require(len({sources(g) for c,t,q,g in group})==1,'changed source transfers')
        if group[1][1] is None:
            require(all(g[-1]=='unproven' for c,t,q,g in group[1:]),'different admission')
            rejected += 1
            continue
        for c,t,q,g in group:
            require(t is not None and g[-1]==f'end {t} -30728' and
                    sum(l.startswith('discard ') for l in g)==2,'bad publication')
        for i,j in pairs:
            stats = results[i,j]
            _,t,q,_ = group[i]
            _,u,v,_ = group[j]
            delta = u-t
            stats.update(jobs=1,publish=t,baseline=u,drain=q,base_drain=v)
            stats['win' if delta>0 else 'tie' if delta==0 else 'loss'] += 1
            for metric in ('best','worst'):
                if metric not in stats or (delta>stats[metric] if metric=='best' else delta<stats[metric]):
                    stats[metric] = delta
                    if j==1:
                        samples[labels[i]+'_'+metric] = [
                            dict(policy=label,input=c.line().strip(),publish=t,drain=q,rows=frames(g))
                            for label,(c,t,q,g) in zip(labels,group,strict=True)]
    require(rejected==1342 and all(r['jobs']==7028 for r in results.values()),'population changed')
    columns = 'jobs publish baseline drain base_drain win tie loss best worst'
    csv = table('policy reference '+columns,
        ([labels[i],labels[j]]+[r[k] for k in columns.split()] for (i,j),r in results.items()))
    return csv,samples


def outputs(binary):
    counts = sweep(binary)
    yield 'share_game.csv',table('remaining allow deny',
        ([k,r['allow'],r['deny']] for k,r in zip(('AB','BA','A','B'),counts,strict=True)))
    data,samples = comparison(binary)
    yield 'share.csv',data
    template = (ROOT/'examples/share.template').read_text()
    yield '../share.html',template.replace('@RUNS@',json.dumps(samples,sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    for name,data in outputs(ROOT/'build/watch'):
        path = ROOT/'examples'/name
        if args.check:
            require(path.read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            path.write_bytes(data.encode())
