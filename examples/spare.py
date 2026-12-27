"""Reuse idle slots after cancellation without predicting write latency."""
import argparse
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.payload import experiment
from examples.spill_source import PROBE, DELAYS, JobDelays, run, expected, compare, history, check
from verify.diagnose import require
from verify.publication import publication
from verify.spare import audit

DATA = ROOT/'examples/spare-data.js'
MASKS = ('101000','1100','1000100','10101')
SHAPES = ((2,3,2,1),(2,5,3,2),(3,4,3,1),(1,7,5,1))
FIRST = (1,3,3,1)
MODES = ('overlap','drain','spare','unused')


@lru_cache(None)
def cut(mask):
    # Replace on the edge after the clipped write. No later job timing enters this choice.
    args,opts = experiment([FIRST],(),tags=(2,4,1))
    opts['posted'] = ('guarded',3,(6,),mask)
    events = expected(*args[:3],28,**opts)['events']
    return next(t+1 for t,e in enumerate(events) if e[:5]==['W',0,2,4,1])


def inputs(old,new,mode,mask=MASKS[0],shape=SHAPES[0],slots=3):
    require(mode in MODES,'unknown controller')
    args,opts = experiment([FIRST,shape],(cut(mask),),tags=(2,4,1))
    m,k,n,d = shape
    budget = 8*slots+max(4,(m+n)*d)
    opts['posted'] = (mode if mode in ('spare','unused') else 'guarded',slots,
                      JobDelays(((old,1),(new,3))),mask)
    opts['replace'] = ('drain' if mode=='drain' else 'overlap',*opts['replace'][1:])
    return (*args[:3],budget),opts


def execute(args,opts):
    job = run(*args,**opts,binary=PROBE)
    compare(job,expected(*args,**opts))
    history(job)
    _,ready,rest,depths = opts['replace']
    publication(job,[args[:2],*rest],opts['reset'],ready)
    paths = check(job,[args[2],*depths])
    if opts['posted'][0] in ('spare','recent'):
        plain = run(*args,**opts)
        require(plain=={k:v for k,v in job.items() if k not in ('sources','occupancy_log')},
                'probe interference')
        audit(job,opts['posted'][1],'older' if opts['posted'][0]=='recent' else 'younger')
    return job,''.join(p[1] for p in paths)


def trial(old,new,mask,shape):
    row = []
    for mode in MODES:
        args,opts = inputs(old,new,mode,mask,shape)
        j,path = execute(args,opts)
        require(j['peak_scratch']==args[3] and j['stale']==2 and
                j['events'][cut(mask)-1][:5]==['W',0,2,4,1], 'different handoff')
        row.append([j['cycles'],path.count('R')])
    return row


def grids():
    for old,new in product(range(4,65),DELAYS):
        yield 0,0,old,new
    for i,j in product(range(len(MASKS)),range(len(SHAPES))):
        if i or j:
            for old,new in product((4,6,9,13,23,41,64),(1,4,7,12,25)):
                yield i,j,old,new


def generate():
    groups = [[],[],[],[]]
    for i,j,old,new in grids():
        row = trial(old,new,MASKS[i],SHAPES[j])
        groups[bool(i)+2*bool(j)].append([i,j,old,new,*row])
    return groups


def stats(rows):
    clocks = [sum(r[m][0] for r in rows) for m in (4,5,6,7)]
    reads = [sum(r[m][1] for r in rows) for m in (4,5,6,7)]
    delta = [r[6][0]-r[4][0] for r in rows]
    return dict(clocks=clocks,reads=reads,wins=sum(d<0 for d in delta),ties=delta.count(0),
                losses=sum(d>0 for d in delta),worst=max(delta),best=min(delta))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    p.add_argument('--case',type=int,nargs=4,metavar=('MASK_ID','SHAPE_ID','OLD','NEW'))
    args = p.parse_args()
    if args.case:
        i,j,old,new = args.case
        if args.write or not (0<=i<len(MASKS) and 0<=j<len(SHAPES) and 4<=old<=64 and 1<=new<=64):
            p.error('indices 0..3, old delay 4..64, new delay 1..64')
        for mode in MODES:
            job,path = execute(*inputs(old,new,mode,MASKS[i],SHAPES[j]))
            print(mode,job['cycles'],'clocks',path,'output',job['c'])
            if mode=='spare':
                print('edge, pending, older, younger, slots')
                for row in job['occupancy_log']:
                    print(*row)
        return
    groups = generate()
    for name,group in zip(('original','mask','shape','both'),groups,strict=True):
        print(name,len(group),stats(group),max(group,key=lambda r:r[6][0]-r[4][0]))
    payload = dict(masks=MASKS,shapes=SHAPES,groups=groups)
    js = 'const spareData = '+json.dumps(payload,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js)
    require(DATA.read_text()==js,'stale comparison')


if __name__=='__main__':
    main()
