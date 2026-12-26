"""Compare issue policies with identical payload, read IDs and reset edges."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.trace_budget import Capture, chain, measure, require

POLICIES = ('eager','head','spare')


def progress(job,cfg):
    """Bound delivery of each resident head after the final reset."""
    trace = job['coupled']
    last = max((t for t in cfg.resets if t<len(trace)),default=-1)
    # Drain one full ID pool, then allow a full service interval for the
    # next head, a registered offer and one ready period.
    limit = 2*(max(cfg.first,cfg.retry)+cfg.reader_tags)+len(cfg.ready)+1
    appended = [t for t,r in enumerate(trace) if r[12]>=0]
    delivered = [t for t,r in enumerate(trace) if r[6]>=0 and r[8]>r[6]]
    require(len(appended)==len(delivered)>0,'unfinished head')
    start = last+1
    for write,send in zip(appended,delivered,strict=True):
        if send>last:
            require(send-max(write,start)<limit,'resident head failed to progress')
            start = send+1


def record(job,summary,cfg):
    progress(job,cfg)
    # A delivered record is never replayed. Its last launch therefore
    # identifies its useful attempt, even for identical packed payloads.
    launches = summary['issues']
    useful = {seq:t for t,seq,_ in launches}
    require(sorted(useful)==list(range(len(summary['delivered']))),'lost record')
    wasted = len(launches)-len(useful)
    require(wasted>=len(summary['stale']),'unexpected stale return')
    return dict(joint=summary['joint'],publish=summary['publish'],
                waits=job.get('recovery_waits',0),stale=len(summary['stale']),
                wasted=wasted,useful=[useful[i] for i in range(len(useful))],launches=launches,
                delivered=summary['delivered'])


def replay(case,ids,policies=POLICIES):
    first,retry,mask,resets = case
    src = chain()
    runs = []
    for policy in policies:
        cfg = Capture(2,0,first,retry,mask,resets,ids,policy)
        job,summary = measure(src,cfg)
        runs.append(record(job,summary,cfg))
    return runs


def original():
    for prefix,edges,d,r in [((),range(40,105),24,64),((62,),range(63,111),24,64),
                             ((43,61),range(62,141),48,128)]:
        for t in edges:
            yield d,r,'1',(*prefix,t)


def extra():
    rng = random.Random(148)
    for i in range(128):
        first,retry = rng.choice((13,31,52,79)),rng.choice((5,33,77,111))
        mask = rng.choice(('10001','0110','0000001','10111'))
        resets = rng.sample(range(12,151),2+i%4)
        if i%2:
            resets.append(resets[0]+1)
        yield first,retry,mask,tuple(sorted(set(resets)))


def compare(a,b,c):
    delta = b['joint']-a['joint']
    c['faster' if delta<0 else 'slower' if delta>0 else 'tie'] += 1
    c['joint'] += delta
    c['publish'] += b['publish']-a['publish']
    c['waits'] += b['waits']
    c['wasted'] += b['wasted']-a['wasted']
    c['stale'] += b['stale']-a['stale']
    c['late'] += sum(y>x for x,y in zip(a['useful'],b['useful'],strict=True))


def sweep(cases):
    stats = {str(n):[Counter(),Counter()] for n in (2,3,4)}
    extremes = {}
    for case,ids in product(cases,(2,3,4)):
        runs = replay(case,ids)
        for policy,b,c in zip(POLICIES[1:],runs[1:],stats[str(ids)],strict=True):
            compare(runs[0],b,c)
            delta = b['joint']-runs[0]['joint']
            key = policy+(' win' if delta<0 else ' loss')
            if delta and (key not in extremes or abs(delta)>abs(extremes[key][0])):
                extremes[key] = [delta,case,ids,runs]
    for key,(delta,case,ids,_) in extremes.items():
        print(key,delta,case,ids)
    print(stats,flush=True)
    return stats,extremes


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    options = parser.parse_args()
    base,witnesses = sweep(original())
    stress,others = sweep(extra())
    data = dict(base=base,stress=stress,witnesses=witnesses,others=others)
    path = ROOT/'examples'/'retry_guard-data.js'
    encoded = 'const recoveryData = '+json.dumps(data,separators=(',',':'))+';\n'
    if options.write:
        path.write_text(encoded)
    require(path.read_text()==encoded,'stale recovery data')
