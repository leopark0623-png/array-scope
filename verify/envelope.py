"""Optional exhaustive NumPy check using absolute grant lists for the entire job."""
import csv
from itertools import combinations
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MASKS = [h for n in range(3) for h in combinations(range(64),n)]
N = len(MASKS)


def grants():
    # Make a finite full-clock calendar. Out-of-range lookups must fail.
    ready = np.ones((N,64),dtype=bool)
    for i,holes in enumerate(MASKS):
        ready[i,list(holes)] = False
    ready = np.tile(ready,36)
    ranks = np.zeros((N,ready.shape[1]+1),dtype=np.int32)
    np.cumsum(ready,axis=1,out=ranks[:,1:])
    # One-based grant indices give the exclusive finish of each transfer.
    ends = np.full_like(ranks,ready.shape[1]+1)
    for i,row in enumerate(ready):
        accepted = np.flatnonzero(row)+1
        ends[i,1:1+len(accepted)] = accepted
    return ranks,ends


def times(ranks,ends,start,end,p,capacity):
    r = np.arange(start,end)[:,None]
    w = np.arange(N)[None,:]
    t = np.zeros((end-start,N),dtype=np.int32)
    panel = 8*p
    demand = 2*panel
    tiles = (24//p)**2
    for tile in range(tiles):
        mac = ends[r,ranks[r,t]+demand]
        stop = mac+16+2*p-2
        if tile+1<tiles:
            # Only acceptances strictly before the last MAC edge can free
            # space for one more offer. A held final beat must still retire.
            first = ranks[r,mac]
            issued = np.minimum(capacity,ranks[r,stop-1]-first+1)
            stop = np.maximum(stop,ends[r,first+issued])
            demand = panel-issued
        t = ends[w,ranks[w,stop]+2*p*p]
    if np.any(t>=ranks.shape[1]):
        raise ValueError('calendar exhausted')
    return t


def check(path):
    ranks,ends = grants()
    with open(path,'rb') as stream:
        values = np.loadtxt(stream,dtype=np.int32)
    if values.shape!=(N*N,4):
        raise ValueError('expected one row of four times per mask pair')
    values = values.reshape(N,N,4)
    for start in range(0,N,32):
        end = min(N,start+32)
        for col,(p,cap) in enumerate(((6,26),(8,8),(8,9),(8,10))):
            predicted = times(ranks,ends,start,end,p,cap)
            bad = np.argwhere(predicted!=values[start:end,:,col])
            if len(bad):
                i,j = bad[0]
                raise ValueError((MASKS[start+i],MASKS[j],p,cap,predicted[i,j],values[start+i,j,col]))
    rows = []
    groups = [(0,1),(1,65),(65,N)]
    for col in (1,2,3):
        for r,(a,b) in enumerate(groups):
            for w,(c,d) in enumerate(groups):
                lead = values[a:b,c:d,0]-values[a:b,c:d,col]
                i,j = np.unravel_index(lead.argmin(),lead.shape)
                x,y = a+i,c+j
                rows.append((14+2*col,r,w,np.sum(lead>0),np.sum(lead==0),np.sum(lead<0),
                             lead.min(),lead.max(),*([-1]*(2-r)),*MASKS[x],*([-1]*(2-w)),
                             *MASKS[y],values[x,y,0],values[x,y,col]))
    with (ROOT/'examples/envelope.csv').open() as f:
        if rows!=[tuple(map(int,row.values())) for row in csv.DictReader(f)]:
            raise ValueError('summary or witness mismatch')
    print(f'Checked {N*N:,} mask pairs, {values.size:,} times and {len(rows)} summaries')


if __name__=='__main__':
    check(sys.argv[1])
