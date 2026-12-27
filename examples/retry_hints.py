"""Replay stalled retry deadlines with optional reset telemetry."""
import argparse
from collections import Counter
from copy import copy
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.visibility import scenario, reference, workload, measure, require
from verify.retry_hints import HintWatch, encode
from verify.visibility import Watch

TAPPED = ROOT/'build'/'hinted'
DATA = ROOT/'examples'/'retry_hints-data.js'
IDLE = [-1,0,0,0]
PROFILES = {
    'short': scenario(8),
    'busy': replace(scenario(8), peer=('rr',16,0,3,0,4,'101','oldest',(3,1))),
    'queued': replace(scenario(5), service=('00001','10000'), first=11, retry=1),
    'fixed': replace(scenario(5), peer=('fixed',2,0,3,0,2,'1','oldest',(3,1))),
}


def reconstruct(job, cfg):
    """Cross-check the post-edge probe by conservation of physical requests."""
    busy = queued = replies = 0
    hints = []
    for row, port, peer in zip(job['coupled'],job['service'],job['peer'],strict=True):
        busy += (row[1]>=0) - (row[3]>=0)
        queued += (row[1]>=0) - port[2]
        replies += peer[3]
        require(0<=queued<=busy<=2 and replies<=cfg.peer[1], 'invalid counters')
        if row[0]:
            hints.append(2*int(busy<2 and not queued) + int(replies==cfg.peer[1]))
    require(hints==job['retry_hints'], 'post-edge flags differ')
    return hints


def silence(watch):
    """Cut the output after the last reset and run until an actual timeout."""
    probe = copy(watch)
    deadline = probe.deadline
    for t in range(probe.edge,deadline+1):
        state = probe.step(t,False,IDLE)
        require(state==('timeout' if t==deadline else 'pending'), 'bad silence verdict')
    return probe.alarm


def inspect(source, cfg, *, compare_binary=False):
    job = measure(*source,cfg,TAPPED)
    flags = reconstruct(job,cfg)
    if compare_binary:
        plain = measure(*source,cfg)
        require(plain=={k:v for k,v in job.items() if k!='retry_hints'}, 'probe perturbed job')
    expected = list(reference(*source[:2],cfg))
    require(expected==job['beats'], 'independent byte mismatch')
    require(len(flags)==len(cfg.resets), 'reset outside run')
    monitors = [Watch(cfg), HintWatch(cfg), HintWatch(cfg), HintWatch(cfg)]
    final = cfg.resets[-1]
    alarms = []
    first = None
    hints = dict(zip(cfg.resets, flags))
    for t,beat in enumerate(expected):
        reset = t in hints
        for mask,watch in enumerate(monitors):
            if mask:
                state = watch.step(t,reset,beat,encode(hints[t]&mask) if reset else None)
            else:
                state = watch.step(t,reset,beat)
            require(state in ('pending','clear'), f'false alarm {cfg} {t} {mask}')
            if t==final:
                require(watch.origin==cfg.resets[0], 'expected one interrupted word')
                alarms.append(silence(watch))
        if t>final and first is None and beat[0]>=0:
            first = t
    require(first is not None and first<=alarms[3]==min(alarms) and max(alarms)==alarms[0],
            'deadline ordering')
    return dict(resets=cfg.resets, flags=flags, offer=first, alarms=alarms)


def interrupted(stream):
    partial = False
    for t,(index,_,_,fire) in enumerate(stream):
        if partial:
            yield t
        if fire:
            partial = index!=3


def sweep(name, base):
    source = workload()
    rows = []
    # Select reset positions from an independent, reset-free stream. Resets
    # suppress the offer even if it would have completed the last byte.
    for start in interrupted(reference(*source[:2],base)):
        row = inspect(source,replace(base,resets=(start,)),compare_binary=True)
        rows.append(row)
        for t in range(start+1,row['offer']+1):
            rows.append(inspect(source,replace(base,resets=(start,t))))
    stats = []
    for i in range(4):
        delays = [r['alarms'][i]-r['resets'][-1] for r in rows]
        stats.append(dict(total=sum(delays),worst=max(delays),
                          tight=sum(r['alarms'][i]==r['offer'] for r in rows),
                          faster=sum(r['alarms'][i]<r['alarms'][0] for r in rows)))
    result = dict(count=len(rows), singles=sum(len(r['resets'])==1 for r in rows),
                  frequencies=sorted(Counter(r['flags'][-1] for r in rows).items()),
                  stats=stats, best=max(rows,key=lambda r:r['alarms'][0]-r['alarms'][3]))
    print(name,result,flush=True)
    return result


def corrupt(source,cfg,width,flips):
    """Flip positions on the final reset only. Preserve every clean sink byte."""
    job = measure(*source,cfg,TAPPED)
    flags = reconstruct(job,cfg)
    require(len(flags)==len(cfg.resets), 'reset outside run')
    symbols = [encode(x,width) for x in flags]
    symbols[-1] ^= flips
    side = dict(zip(cfg.resets,symbols))
    w = HintWatch(cfg,width)
    deadline = None
    for t,beat in enumerate(job['beats']):
        w.step(t,t in side,beat,side.get(t))
        if t==cfg.resets[-1]:
            deadline = w.deadline
    return dict(status=w.status,alarm=w.alarm,fallbacks=w.fallbacks,symbols=symbols,
                deadline=deadline,flags=w.flags)


def replay_table():
    source = workload()
    cfg = replace(PROFILES['short'],resets=(11,12))
    clean = inspect(source,cfg,compare_binary=True)
    rows = {}
    for width in (3,5):
        rows[width] = [corrupt(source,cfg,width,x) for x in range(1<<width)]
        for x,row in enumerate(rows[width]):
            if 1<=x.bit_count()<=(1 if width==3 else 2):
                require(row['fallbacks']==1 and row['deadline']==clean['alarms'][0]
                        and row['status']=='clear','fault failed to fall back')
    require(rows[3][3]['alarm']==33 and clean['offer']==41,'lost false alarm witness')
    return dict(clean=clean,rows=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    p.add_argument('--profile',choices=PROFILES)
    p.add_argument('--resets',nargs='+',type=int)
    p.add_argument('--width',type=int,choices=(3,5),default=5)
    p.add_argument('--xor',type=int,default=0)
    args = p.parse_args()
    if args.profile:
        edges = args.resets
        if (args.write or not edges or sorted(set(edges))!=edges or len(edges)>3 or
                not 0<=edges[0]<=edges[-1]<8192 or not 0<=args.xor<2**args.width):
            p.error('use one to three increasing reset clocks and an in-range XOR mask')
        cfg = replace(PROFILES[args.profile],resets=tuple(edges))
        source = workload()
        try:
            row = inspect(source,cfg,compare_binary=True)
            row['clean_replay'] = corrupt(source,cfg,args.width,args.xor)
        except (AssertionError,ValueError,RuntimeError) as exc:
            p.error(str(exc))
        print(json.dumps(row,indent=2))
        return
    if args.resets or args.xor or args.width!=5:
        p.error('select a profile for replay')
    results = {name:sweep(name,cfg) for name,cfg in PROFILES.items()}
    results['replay'] = replay_table()
    js = 'const retryHints = '+json.dumps(results,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js)
    require(DATA.read_text()==js,'stale hint results')


if __name__=='__main__':
    main()
