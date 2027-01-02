"""Direct capped replays of early placement, late placement and arithmetic grants."""
from pathlib import Path
from random import Random
import json
import sys

from batch_pair import capture
from decision_work import FULL, cost
from drain_sweep import PAUSES, workloads
from grant_pool import CAP, holdout, run as early
from lookahead import finish
from shape_sweep import matrix

PAGE = Path(__file__).resolve().parents[1]/'late-grant.html'


def run(pairs,pause,policy,space,limit=CAP,advance=16):
    if policy==-1:
        return early(pairs,pause,11,space,limit,advance)
    logs,info = {},{}
    limits = dict.fromkeys(pairs,limit) if isinstance(limit,int) else limit
    rows = capture(pairs,pause,0,7,matrix=True,drain=True,work=(limits,policy,logs),
                   setup=info,advance=advance,pool=space,late=True)
    return rows,logs,info


def fresh(count=1200):
    rng = Random(316)
    left = {k[:2]:a for k,(a,b) in workloads()}

    def mask():
        w = rng.choice((9,14,19,27,34,43,55,62))
        # Include clustered grants as well as irregular service.
        n = rng.choice((1,2,w//3,w-1,w))
        start = rng.randrange(w)
        ones = ({(start+i)%w for i in range(n)} if rng.randrange(2)
                else set(rng.sample(range(w),n)))
        return ''.join('1' if i in ones else '0' for i in range(w))

    for _ in range(count):
        key = rng.choice(list(left))
        first = rng.randint(1,2),rng.randint(1,5),rng.randint(1,2)
        suffix = tuple((rng.randint(1,4),rng.randint(1,5),rng.randint(1,5)) for i in range(2))
        r,w,u = mask(),mask(),mask()
        a,b = matrix(*first)
        job = dict(left[key],a=a,b=b,read=r,write=w,reader_ready=u,
                   update=matrix(*suffix[0]),replacement=matrix(*suffix[1]))
        yield (*key,first,r,w,u,suffix),(left[key],job)


def witness():
    masks = ('100011','1'*17,'0'*47+'1')
    return {k:v for k,v in holdout() if k[3:6]==masks}


def replay(pairs,pause,space):
    k, = pairs
    out = []
    for policy in (-1,0,1):
        rows,logs,info = run(pairs,pause,policy,space)
        full = run(pairs,pause,policy,space,FULL)
        out.append([cost(full[1][k]),finish(rows[k]),*info[k][3:6]])
    return out


def stats(pairs,pause,spaces,validate=None):
    fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
    ref = capture(pairs,pause,0,7,matrix=True,drain=True)
    if validate:
        validate(pairs,pause,0,ref)
    for space in spaces:
        for policy in (-1,0,1):
            rows,logs,info = run(pairs,pause,policy,space)
            if policy==-1:
                base = rows
            total = [0]*11
            for k,(ahead,setup,ready,built,mask,size,*extra) in info.items():
                expired = bool(logs[k]) and logs[k][-1][-1]<0
                work = cost(logs[k])
                used = sum(len(m) for i,m in enumerate(k[3:6]) if built>>i&1)
                claimed = sum(len(m) for i,m in enumerate(k[3:6]) if mask>>i&1)
                if size!=claimed or size>space or built & ~mask or built & ~ready:
                    raise AssertionError(('payload',k))
                if work>CAP or (expired and work!=CAP) or rows[k]!=(fixed[k] if expired else ref[k]):
                    raise AssertionError(('schedule',k))
                controls,hits,direct = extra or (0,0,0)
                if controls+hits+direct+setup>work or (controls and ready!=7):
                    raise AssertionError(('accounting',k))
                change = finish(base[k])-finish(rows[k])
                row = [finish(fixed[k])-finish(rows[k]),ahead+work,int(expired),size,
                       size-used,controls,hits,direct,int(change>0),int(change<0),setup]
                for i,n in enumerate(row):
                    total[i] += n
            yield total


def experiment(validate=None):
    result = []
    for pairs,pauses,spaces in ((dict(workloads()),PAUSES,[57]),
                                (dict(holdout()),(3,),[16,17,57,71,192]),
                                (dict(fresh()),(5,),[0,17,57,71,192])):
        batches = [list(stats(pairs,p,spaces,validate)) for p in pauses]
        totals = [[sum(v) for v in zip(*rows)] for rows in zip(*batches)]
        result.append(dict(count=len(pairs)*len(pauses),spaces=spaces,rows=totals))
    case = witness()
    return dict(groups=result,prices=sensitivity(),example={b:replay(case,3,b) for b in (0,16,17,23,57,71,192)})


def pricing(pairs,pause,space=57):
    """Reprice successful arithmetic queries without changing the grant sequence."""
    fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
    rows,logs,info = run(pairs,pause,1,space)
    totals = []
    for price in (1,2,3,4):
        saved = 0
        for k,v in info.items():
            if cost(logs[k])+(price-1)*v[8]<=CAP:
                saved += finish(fixed[k])-finish(rows[k])
        totals.append(saved)
    return totals


def sensitivity():
    pairs = dict(workloads())
    sums = [sum(row) for row in zip(*(pricing(pairs,p) for p in PAUSES))]
    return [sums,pricing(dict(holdout()),3),pricing(dict(fresh()),5)]


def sync(data,write=False):
    tag = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(tag)
    old,end = rest.split('</script>',1)
    new = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+tag+new+'</script>'+end,encoding='utf8')
    elif old!=new:
        raise AssertionError('stale replay')


if __name__=='__main__':
    if sys.argv[1:]==["--price"]:
        print(sensitivity())
        sys.exit()
    data = experiment()
    print(json.dumps(data))
    sync(data,'--write' in sys.argv)
