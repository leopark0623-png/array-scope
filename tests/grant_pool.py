"""Compare descriptor-only allocation with eight measured table subsets."""
from pathlib import Path
from random import Random
import json
import sys

from batch_pair import capture
from decision_work import FULL, cost
from drain_sweep import PAUSES, workloads
from lookahead import finish
from shape_sweep import matrix

PAGE = Path(__file__).resolve().parents[1]/'grant-pool.html'
ORDERS = ((0,1,2),(1,0,2),(2,1,0),(1,0,2))
CAP = 512


def run(pairs,pause,policy,space,limit=CAP,advance=16):
    info,logs = {},{}
    limits = dict.fromkeys(pairs,limit) if isinstance(limit,int) else limit
    rows = capture(pairs,pause,0,7,matrix=True,drain=True,
                   work=(limits,policy,logs),setup=info,advance=advance,pool=space)
    return rows,logs,info


def holdout(count=1200):
    # Disjoint widths and a mixture of dense, sparse and fully open masks.
    rng = Random(315)
    left = {k[:2]:a for k,(a,b) in workloads()}
    def mask():
        width = rng.choice((4,6,8,12,17,24,33,48,64))
        ones = rng.choice((1,2,width//2,width-1,width))
        indices = set(rng.sample(range(width),ones))
        return ''.join('1' if i in indices else '0' for i in range(width))
    def shape():
        return rng.randint(1,4),rng.randint(1,5),rng.randint(1,5)
    for i in range(count):
        first = (1,1,1) if i%3==0 else (2,rng.randint(1,5),rng.randint(1,2))
        suffix = shape(),shape()
        r,w,u = mask(),mask(),mask()
        key = rng.choice(list(left))
        a,b = matrix(*first)
        job = dict(left[key],a=a,b=b,read=r,write=w,reader_ready=u,
                   update=matrix(*suffix[0]),replacement=matrix(*suffix[1]))
        yield (*key,first,r,w,u,suffix),(left[key],job)


def widths(k):
    return [len(m) if len(m)>1 else 0 for m in k[3:6]]


def eligible(k,advance=16):
    m,_,n = k[2]
    if max(m,n)>2:
        return 0
    active = 2
    if any(x>2 or z>2 for x,y,z in k[6]):
        active |= 1
    if m*n>1:
        active |= 4
    for ch,bits in enumerate(k[3:6]):
        advance -= len(bits)
        if advance>=0 and '0' not in bits:
            active &= ~(1<<ch)
    return active


def choose(sizes,order,allowed,space):
    used = mask = 0
    for i in order:
        w = sizes[i]
        if w and allowed & (1<<i) and used+w<=space:
            used += w
            mask |= 1<<i
    return mask


def measure(pairs,pause,validate=None,checks=()):
    fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
    ref = capture(pairs,pause,0,7,matrix=True,drain=True)
    if validate:
        validate(pairs,pause,0,ref)
    costs = []
    for mask in range(8):
        rows,logs,info = run(pairs,pause,mask,192,FULL)
        if rows!=ref:
            raise AssertionError(('calendar',mask,pause))
        costs.append({k:cost(trace) for k,trace in logs.items()})
        for k,trace in logs.items():
            if any(t[3]<0 for t in trace):
                raise AssertionError('uncapped cutoff')
            sizes = widths(k)
            allocation = choose(sizes,ORDERS[0],mask,192)
            if info[k][4:]!=(allocation,sum(w for i,w in enumerate(sizes) if allocation & (1<<i))):
                raise AssertionError(('space',k,mask,info[k]))
    records = {}
    for k in pairs:
        gain = finish(fixed[k])-finish(ref[k])
        work = [c[k] for c in costs]
        sizes = widths(k)
        used = [sum(w for i,w in enumerate(sizes) if mask & (1<<i)) for mask in range(8)]
        for mask,v in enumerate(work):
            if v!=work[0]+sum(work[b]-work[0] for b in (1,2,4) if mask & b):
                raise AssertionError(('channel interference',k,mask))
        if gain<0:
            raise AssertionError(('finish',k))
        records[k] = sizes,eligible(k),used,work,gain,info[k][0]
    for policy,space in checks:
        rows,logs,report = run(pairs,pause,policy,space)
        for k,(sizes,active,used,work,gain,ahead) in records.items():
            budget = space[k] if isinstance(space,dict) else space
            m = choose(sizes,ORDERS[policy-8],active if policy==11 else 7,budget)
            a,setup,counts,built,selected,payload = report[k]
            if (a,selected,payload)!=(ahead,m,used[m]) or built & ~m or payload>budget:
                raise AssertionError(('placement',k,report[k]))
            due = work[m]
            if cost(logs[k])!=min(CAP,due) or setup>min(CAP,due):
                raise AssertionError(('charge',k))
            if rows[k]!=(fixed[k] if due>CAP else ref[k]):
                raise AssertionError(('cutoff',k))
    return records


def curve(batches):
    # A policy can switch only when another complete subset fits.
    delta = [[[0]*4 for _ in range(193)] for _ in range(5)]
    count = 0
    for records in batches:
        count += len(records)
        for sizes,active,used,work,gain,ahead in records.values():
            last = [(0,0,0,0)]*5
            for space in sorted(set(used)):
                picks = [choose(sizes,o,active if j==3 else 7,space)
                         for j,o in enumerate(ORDERS)]
                # Hindsight lower bound on work, with smaller payload on ties.
                picks.append(min((w,used[m],m) for m,w in enumerate(work)
                                 if used[m]<=space)[2])
                for j,m in enumerate(picks):
                    due = work[m]
                    row = (ahead+min(CAP,due),int(due>CAP),gain if due<=CAP else 0,used[m])
                    if row==last[j]:
                        continue
                    target = delta[j][space]
                    for i,v in enumerate(row):
                        target[i] += v-last[j][i]
                    last[j] = row
    for series in delta:
        for space in range(1,193):
            for i,v in enumerate(series[space-1]):
                series[space][i] += v
    return dict(pairs=count,series=delta)


def experiment(validate=None):
    fixtures = dict(workloads())
    groups = []
    for pairs,pauses in ((fixtures,PAUSES),(dict(holdout()),(3,))):
        checks = [(11,8),(11,48),(9,8)]
        if validate:
            checks += ([(11,57),(10,41),(10,42)] if pauses==PAUSES else
                       [(11,b) for b in (16,17,57,71,192)])
        groups.append(curve(measure(pairs,p,validate,checks) for p in pauses))
    return groups


def sync(data,write=False):
    mark = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(mark)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+mark+payload+'</script>'+end,encoding='utf8')
    elif payload!=saved:
        raise AssertionError('stale allocation data')


if __name__=='__main__':
    groups = experiment()
    for group in groups:
        print('pairs bytes policy work cutoffs saved reserved')
        for b in (0,8,16,32,48,64,192):
            for p,rows in enumerate(group['series']):
                print(group['pairs'],b,p+8 if p<4 else 'hindsight',*rows[b])
    sync(groups,'--write' in sys.argv)
