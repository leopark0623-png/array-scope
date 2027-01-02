"""Separate arithmetic prices from the time of grant-table placement."""
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
import json
import sys

from batch_pair import capture
from decision_work import FULL, cost
from drain_sweep import PAUSES, workloads
from grant_pool import CAP, holdout
from late_grant import fresh, run as prior, witness
from lookahead import finish
from shape_sweep import matrix

PAGE = Path(__file__).resolve().parents[1]/'hybrid-grant.html'
PRICES = list(product(range(1,5),repeat=3))


def run(pairs,pause,policy,prices=(1,1,1),limit=CAP,space=57,advance=16):
    logs,info = {},{}
    limits = dict.fromkeys(pairs,limit) if isinstance(limit,int) else limit
    rows = capture(pairs,pause,0,7,matrix=True,drain=True,work=(limits,policy,logs),
                   setup=info,advance=advance,pool=space,late=True,prices=prices)
    return rows,logs,info


def mixed():
    rng = Random(317)
    left = {k[:2]:a for k,(a,b) in workloads()}

    def mask():
        n = rng.choice((1,3,7,11,13,21,29,37,45,53,61))
        ones = rng.choice((1,1,n,max(1,n//2),min(n,3)))
        positions = set(rng.sample(range(n),ones))
        return ''.join('1' if i in positions else '0' for i in range(n))

    for _ in range(1200):
        key = rng.choice(list(left))
        first = rng.randint(1,2),rng.randint(1,5),rng.randint(1,2)
        suffix = tuple((rng.randint(1,4),rng.randint(1,5),rng.randint(1,5)) for i in range(2))
        r,w,u = mask(),mask(),mask()
        a,b = matrix(*first)
        job = dict(left[key],a=a,b=b,read=r,write=w,reader_ready=u,
                   update=matrix(*suffix[0]),replacement=matrix(*suffix[1]))
        yield (*key,first,r,w,u,suffix),(left[key],job)


def demand(unit,counts,prices):
    return unit+sum(n*(p-1) for n,p in zip(counts,prices))


def measure(pairs,pauses,validate=None):
    hist = [Counter() for _ in range(3)]
    baseline = 0
    for pause in pauses:
        fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
        ref = capture(pairs,pause,0,7,matrix=True,drain=True)
        if validate:
            validate(pairs,pause,0,ref)
        early = prior(pairs,pause,-1,57)[0]
        for policy,bins in enumerate(hist):
            rows,logs,setup = run(pairs,pause,policy,limit=FULL)
            if rows!=ref:
                raise AssertionError('unrestricted forecast')
            if validate:
                limited = run(pairs,pause,policy,(1,1,2))
            for k,v in setup.items():
                n = cost(logs[k])
                gain = finish(fixed[k])-finish(rows[k])
                old = finish(fixed[k])-finish(early[k])
                if policy==0:
                    baseline += old
                if old not in (0,gain) or gain<0 or sum(v[9:])!=v[8] or v[5]>57:
                    raise AssertionError(('accounting',k))
                bins[n,v[9:],gain,old,v[5]] += 1
                if validate:
                    due = n+v[11]
                    trace = limited[1][k]
                    expected = fixed[k] if due>CAP else ref[k]
                    if (cost(trace)!=min(due,CAP) or limited[0][k]!=expected or
                            bool(trace and trace[-1][-1]<0)!=(due>CAP)):
                        raise AssertionError(('direct cutoff',pause,policy,k))
    return dict(count=len(pairs)*len(pauses),baseline=baseline,
                series=[[score(bins,p) for p in PRICES] for bins in hist])


def score(bins,prices):
    saved = faster = slower = cut = work = storage = 0
    for (n,counts,gain,old,size),freq in bins.items():
        due = demand(n,counts,prices)
        delta = gain if due<=CAP else 0
        saved += freq*delta
        faster += freq*(delta>old)
        slower += freq*(delta<old)
        cut += freq*(due>CAP)
        work += freq*min(due,CAP)
        storage += freq*size
    return [saved,faster,slower,cut,work,storage]


def boundaries():
    k = (3,4,(1,1,1),'11000','11000','1',((3,2,3),(3,2,3)))
    yield {k:dict(workloads())[k]},11,57
    k = (2,2,(1,4,2),'0'+'1'*8,'1'*27+'0'+'1'*27,'1'*8+'0'+'1'*46,((1,3,2),(2,4,4)))
    yield {k:dict(fresh())[k]},5,57
    yield witness(),3,17
    k = (3,4,(1,5,1),'00000000011000','1'*14,
         '00110011001001001110100001110101000000000011000000001000000110',
         ((4,4,1),(3,2,1)))
    yield {k:dict(fresh())[k]},5,16


def replay(pairs,pause,space):
    k, = pairs
    fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
    results = []
    for policy in range(3):
        rows,logs,setup = run(pairs,pause,policy,limit=FULL,space=space)
        v = setup[k]
        results.append([cost(logs[k]),*v[9:],finish(rows[k]),finish(fixed[k]),v[5],v[6]])
    return results


def experiment(validate=None):
    groups = [measure(dict(source()),pauses,validate) for source,pauses in
              ((workloads,PAUSES),(holdout,(3,)),(fresh,(5,)),(mixed,(7,)))]
    return dict(groups=groups,cases=[replay(*case) for case in boundaries()])


def sync(data,write=False):
    tag = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(tag)
    old,end = rest.split('</script>',1)
    new = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+tag+new+'</script>'+end,encoding='utf8')
    elif old!=new:
        raise AssertionError('stale hybrid data')


if __name__=='__main__':
    data = experiment()
    for group in data['groups']:
        for p in ((1,1,1),(1,1,2),(1,1,4),(2,1,1),(1,2,1),(2,2,2)):
            print(group['count'],group['baseline'],p,[a[PRICES.index(p)] for a in group['series']])
    print(data['cases'])
    sync(data,'--write' in sys.argv)
