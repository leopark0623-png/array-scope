"""Stress a retained result while both later products change shape."""
from itertools import product

from batch_pair import cases, capture, differences
from shape_sweep import matrix, report

SCALAR = (1,1,1)
WIDE = (3,2,3)
FIRST = (SCALAR,(1,1,2),(2,1,2),(2,3,2))
SUFFIX = ((SCALAR,WIDE),(WIDE,SCALAR),(WIDE,WIDE),(SCALAR,SCALAR),((2,2,3),(1,1,2)))
READ = ('1','10','10000','11000','0100011','10111','1110000001')
WRITE = ('1','10','11000','10001','101')
READER = ('1','0000001','0'*22+'1','0'*40+'11')
PAUSES = (0,2,11)
LABELS = ('fixed','launch','aligned','drain')


def workloads():
    left = {k[:2]:v[0] for k,v in cases() if k[2:]==(1,0)}
    for dims,suffix,r,w,u in product(FIRST,SUFFIX,READ,WRITE,READER):
        a,b = matrix(*dims)
        job = dict(left[1,0],a=a,b=b,read=r,write=w,reader_ready=u,
                   update=matrix(*suffix[0]),replacement=matrix(*suffix[1]))
        for key in ((2,2),(3,4),(2,0)):
            yield (*key,dims,r,w,u,suffix),(left[key],job)


def sweep(pairs,pause,delay=0):
    return [capture(pairs,pause,d,mode,matrix=True,drain=True)
            for d,mode in ((-1,3),(delay,3),(delay,4),(delay,5))]


def stats(base,rows):
    wins,losses,worst,savings,_,late = report(base,rows)
    producer = differences(base,rows)
    hidden = sum(b[2]<=ref[2] and b[3]>max(ref[2:4])
                 for key,(_,ref) in base.items() for _,b in [rows[key]])
    return (producer[0],producer[4],wins,losses,hidden,worst,savings,late)


if __name__=='__main__':
    pairs = dict(workloads())
    print('idle policy A_saved producer_losses wins losses hidden worst saved late_readers')
    for pause in PAUSES:
        rows = sweep(pairs,pause)
        for name,table in zip(LABELS,rows):
            print(pause,name,*stats(rows[0],table),flush=True)
        for target in (1,3):
            def delta(key):
                return max(rows[target][key][1][2:4])-max(rows[0][key][1][2:4])
            witness = max(pairs,key=delta) if target==1 else min(pairs,key=delta)
            print(witness,[table[witness][1] for table in rows],flush=True)
