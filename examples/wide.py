"""Compare one-slot replacement on a fixed grid and a second set of shapes."""
import argparse
import csv
import io
import json
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.return_lane import checked
from examples.tail_order import TRAP, matrices
from verify.clean_pair import WIDTH_POLICIES, explain
from verify.posted import LogicalDelays


def workload(cols,inner):
    if cols not in range(1,17) or inner not in range(2,11):
        raise ValueError('unsupported shape')
    if cols==5 and inner in (4,6):
        return matrices(inner)
    a = [[2,-3,4,5,-7,1,11,-9,13,-6][:inner]]
    b = [[((17*i+11*j)%31)-15 for j in range(cols)] for i in range(inner)]
    return a,b,2,128+2*(1+cols)


def replay(policy,mask,delays,logical=True,cols=5,inner=6,reset=-1):
    if policy not in WIDTH_POLICIES:
        raise ValueError('unknown retention policy')
    args = workload(cols,inner)
    table = LogicalDelays(delays)
    job = checked(args,refill='dual',queue=(6,(1,),mask),lane='rr',reset=reset,
                  posted=(policy,10,table if logical else delays,mask))
    uses,changes = explain(job,policy,10)
    a,b,_,budget = args
    sums = [sum(x*y for x,y in zip(a[0],column)) for column in zip(*b)]
    if job['c']!=sums or job['scratch']!=budget:
        raise ValueError('result or storage mismatch')
    return job,uses,changes


def designs(mixed):
    if mixed:
        rng = Random(130)
        for phase in range(1,32):
            for cols in (3,5,7,9):
                for inner in (5,6,8,10):
                    yield format(phase,'05b'),cols,inner,tuple(rng.randint(1,24) for _ in range(7))
    else:
        for mask in ('1','0001','00011'):
            for a in range(1,21):
                for b in range(1,21):
                    yield mask,5,6,(a,b)


def sweep(mixed,logical):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['ready','cols','inner','delays',
                     *(p+'_'+k for p in WIDTH_POLICIES for k in ('bytes','clocks')),
                     'wide_swaps','guarded_swaps','guarded_holds'])
    for mask,cols,inner,delays in designs(mixed):
        costs,swaps = [],[]
        for p in WIDTH_POLICIES:
            job,uses,changes = replay(p,mask,delays,logical,cols,inner)
            costs.extend([job['bytes']['R'],job['cycles']])
            if p in ('wide','guarded'):
                swaps.append(sum(c.reason=='upgrade' for c in changes))
            if p=='guarded':
                swaps.append(sum(c.reason=='read-wait' for c in changes))
        writer.writerow([mask,cols,inner,'/'.join(map(str,delays)),*costs,*swaps])
    return out.getvalue()


CASES = (
    ('A useful swap', '00011', 5,6,TRAP),
    ('Protect a waiting read', '0001', 5,6,(6,)),
    ('Seven outputs · logical win', '01110', 7,6,(9,14,7,16,16,22,1)),
    ('Nine outputs · logical loss', '11011', 9,10,(20,3,6,6,13,22,23)),
    ('Serial win', '01011', 9,8,(1,3,24,24,17,5,24)),
    ('Serial loss', '00110', 7,10,(10,9,20,5,9,12,14)),
)


def demo():
    rows = []
    for title,mask,cols,inner,ds in CASES:
        modes = []
        for logical in (True,False):
            group = []
            for p in WIDTH_POLICIES[2:]:
                job,uses,changes = replay(p,mask,ds,logical,cols,inner)
                decisions = [[c.clock,job['events'][c.clock][0],c.reason,c.writer,c.other]
                             for c in changes if c.reason in ('upgrade','read-wait')]
                group.append(dict(policy=p,clocks=job['cycles'],reads=job['bytes']['R'],
                                  uses=uses,decisions=decisions))
            modes.append(group)
        rows.append(dict(title=title,mask=mask,cols=cols,inner=inner,ds=ds,modes=modes))
    return 'const wideCases = '+json.dumps(rows,separators=(',',':'))+';\n'


def save(name,data,write):
    path = ROOT/'examples'/name
    if write:
        path.write_text(data,encoding='utf8')
    elif path.read_text(encoding='utf8')!=data:
        raise ValueError('stale '+name)
    print(name,'verified',flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--sweep',action='store_true')
    args = parser.parse_args()
    save('wide.js',demo(),args.write)
    if args.sweep:
        for mixed,group in [(True,'mixed'),(False,'grid')]:
            for logical,mode in [(True,'logical'),(False,'serial')]:
                save(f'wide-{group}-{mode}.csv',sweep(mixed,logical),args.write)
