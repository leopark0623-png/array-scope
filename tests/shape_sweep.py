"""Bound recovery using the first tile and all writes in a cold product."""
from itertools import product

from batch_pair import cases, capture, differences

LEFT = ((1,0),(1,1),(2,0),(2,2),(3,4))
SHAPES = ((1,1,1),(1,2,1),(1,1,2),(2,1,2),(2,3,2),(1,2,3),(3,2,3),(4,5,5))
READS = ('1','10','10000','11000','1001','10100','1100010','0100011')
WRITES = ('1','10','00101','11000','10001')
READERS = ('1','10100','0000001')


def matrix(m,k,n):
    values = (-128,127,-1,0,13,-61,94)
    a = [[values[(3*i+j)%7] for j in range(k)] for i in range(m)]
    b = [[values[(i+2*j+1)%7] for j in range(n)] for i in range(k)]
    return a,b


def workloads():
    left = {k[:2]:v[0] for k,v in cases() if k[2:]==(1,0)}
    seed = left[1,0]
    for dims,r,w,u in product(SHAPES,READS,WRITES,READERS):
        a,b = matrix(*dims)
        job = dict(seed,a=a,b=b,read=r,write=w,reader_ready=u)
        for key in LEFT:
            yield (*key,dims,r,w,u),(left[key],job)


def sweep(pairs,pause,delay=0):
    return [capture(pairs,pause,d,m,matrix=True)
            for d,m in [(-1,0),(delay,0),(delay,1),(delay,2),(delay,3)]]


def report(base,rows):
    delta = [max(rows[k][1][2:4])-max(b[2:4]) for k,(_,b) in base.items()]
    retired = sum(b[3]>=b[1] for _,b in rows.values())
    late = sum(b[3]>b[2] for _,b in rows.values())
    return (sum(d<0 for d in delta),sum(d>0 for d in delta),max(delta),
            -sum(delta),retired,late)


if __name__=='__main__':
    pairs = dict(workloads())
    for pause in (0,2,11):
        base,*tests = sweep(pairs,pause)
        for name,rows in zip(('unrestricted','scalar','matrix','launch'),tests):
            print(pause,name,differences(base,rows),report(base,rows),flush=True)
            key = max(rows,key=lambda k:rows[k][1][2]-base[k][1][2])
            if rows[key][1][2]>base[key][1][2]:
                print(key,base[key],rows[key],flush=True)
