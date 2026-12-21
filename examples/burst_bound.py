"""Per-fault lower bound for the shared-port six-tile burst retry."""
from functools import lru_cache
from itertools import product
from math import lcm
import json
import sys

from cap_search import FULL, TILES
from disturbance import ROOT, JOBS, MASKS, DEADLINE, capture, read, shift
from pressure import transfers, match, load
from verify.retention import calendar

BURST = '000111'
MASK = MASKS[:6]+(BURST,)+MASKS[7:]
PERIOD = lcm(len(BURST),2,5)


def duration(caps,r,w,loss):
    """Clock of first commit offer. Time zero is the first demand cycle."""
    t = staged = ordinal = 0

    def take():
        nonlocal t,ordinal
        # Count eligible read slots. The selected byte needs a second grant.
        needed = 1+int(ordinal==loss)
        while needed:
            needed -= BURST[(r+t)%len(BURST)]=='1'
            t += 1
        ordinal += 1

    for (need,span,output),limit in zip(TILES,(*caps,0)):
        for _ in range(need-staged):
            take()
        end = t+span
        staged = 0
        while t<end and staged<limit:
            take()
            staged += 1
        # Write only after compute and any held offer have both finished.
        t = max(end,t)
        t += int((t+w)%2==0)+2*output-1
    return t


def minima(audit=False):
    best = {}
    labels = load('pressure','pressure')['labels']
    for r,w in product(range(6),range(2)):
        opts = shift(MASK[:4]+(3,)+MASK[5:],(r,w,0))
        for caps in product(*(range(n+1) for n in FULL)):
            if audit:
                clean = calendar(JOBS[2],0,2,*opts,caps=caps)[2]
                beats = [e for e in clean if read(e)]
                if [[e['target'],e['panel'],e['offset']] for e in beats]!=labels:
                    raise ValueError('changed order')
            for j in range(-1,17):
                d = duration(caps,r,w,j)
                if audit:
                    frames = clean if j<0 else calendar(JOBS[2],0,2,*opts,caps=caps,
                                                       deny=beats[j]['cycle'])[2]
                    first = next(e['cycle'] for e in frames if e['phase']=='commit')
                    if first!=d:
                        raise ValueError((r,w,caps,j,d,first))
                key = r,w,j
                best[key] = min(best.get(key,(float('inf'),())),(d,caps))
    return best


def earliest(best,key,reset,j):
    r,w,k = key
    options = []
    for wait in range(PERIOD):
        t = reset+1+wait
        d,caps = best[(t+r)%6,(t+w)%2,j]
        end = t+d+(4-k-t-d)%5+1
        options.append((end,wait,caps))
    return min(options)


def study(audit=False):
    best = minima(audit)
    lookup = load('lookup','lookup')['data']
    out = []
    for i,key in enumerate(product(range(6),range(2),range(5))):
        _,reset,clean,events = lookup[BURST][i]
        reference = lookup['001101'][i][1]
        for j in range(-1,17):
            pair = (clean if j<0 else events[j])[3]
            end,wait,caps = earliest(best,key,reset,j)
            # Diagnostic only. Keep the burst suffix and change just the cut time.
            shifted = earliest(best,key,reference,j)[0]
            if end>pair:
                raise ValueError('pair beats lower bound')
            out.append([key,j,pair,end,wait,caps,shifted])
    return out


def confirm(binary,rows):
    for key,group in group_rows(rows):
        base = capture(binary,key,repeat=6,masks=MASK)
        ref = transfers(base)
        targets = [k for k in ref if k[0]==2]
        @lru_cache(None)
        def clean(wait,caps):
            v = capture(binary,key,fixed=wait,repeat=6,caps=[caps],masks=MASK)
            return len(v['trace']),match(ref,v)
        for _,j,_,end,wait,caps,_ in group:
            t,reads = clean(wait,tuple(caps))
            if j>=0:
                ident = targets[j]
                tick = reads[ident]['cycle']
                v = capture(binary,key,tick,fixed=wait,repeat=6,caps=[caps],masks=MASK)
                if match(ref,v)[ident]['cycle']<=tick:
                    raise ValueError('wrong loss')
                t = len(v['trace'])
            if t!=end:
                raise ValueError((key,j,end,t))


def group_rows(rows):
    for i in range(0,len(rows),18):
        group = rows[i:i+18]
        if [v[1] for v in group]!=list(range(-1,17)) or any(v[0]!=group[0][0] for v in group):
            raise ValueError('incomplete start')
        yield group[0][0],group


if __name__=='__main__':
    audit = '--audit' in sys.argv
    rows = study(audit)
    if audit:
        confirm(ROOT/'build/arrayscope',rows)
        print('Matched 93312 service calendars and 1080 C++ witnesses')
    for clean in (True,False):
        a = [v for v in rows if (v[1]<0)==clean]
        print('clean',clean,'pair, informed, shifted reset',
              [sum(v[i]>DEADLINE for v in a) for i in (2,3,6)],
              'rescued by reset change',sum(v[3]>DEADLINE>=v[6] for v in a),
              'lost',sum(v[6]>DEADLINE>=v[3] for v in a))
    (ROOT/'build/burst-winners.json').write_text(json.dumps(rows)+'\n')
