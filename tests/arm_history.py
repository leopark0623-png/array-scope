"""Cold-start scheduling experiments on ordered streams of matrix pairs."""
from collections import OrderedDict
from pathlib import Path
import json
import sys

from forecast_window import CAP, SETUP, capture, cost, finish, workloads

PAGE = Path(__file__).resolve().parents[1]/'arm-history.html'
TAGS = {(2,2):0, (3,4):1, (2,0):2}
ORDERS = ('Cyclic', 'Grouped', 'Mixed', 'Aliased', 'Bursts')
CONFIGS = ((2,0), (2,1), (3,1), (3,2))


def run(pairs,pause,tags,slots,policy,pattern='1',release=0,search=None,prune=False):
    logs,info = {},{}
    windows = {k:(tags[k],release) for k in pairs}
    rows = capture(pairs,pause,0,7,matrix=True,drain=True,
                   work=(dict.fromkeys(pairs,CAP),2,logs),setup=info,advance=SETUP,
                   pool=57,late=True,phase=(8,1),response=pattern,
                   windows=windows,history=(slots,policy),search=search,prune=prune)
    return rows,logs,info


def order(pairs,name):
    keys = list(pairs)
    if name=='Grouped':
        keys.sort(key=lambda k:TAGS[k[:2]])
    elif name=='Mixed':
        # Turn ABC ABC into ABA CBC without changing the corpus.
        for i in range(2,len(keys),6):
            keys[i],keys[i+1] = keys[i+1],keys[i]
    elif name=='Bursts':
        # One ambiguous tag. The context changes after each run of four.
        keys = [k for i in range(0,len(keys),12) for j in range(3) for k in keys[i+j:i+12:3]]
    tags = {k:0 if name in ('Aliased','Bursts') else TAGS[k[:2]] for k in keys}
    return {k:pairs[k] for k in keys},tags


def audit(pairs,tags,slots,policy,base,result,release=0):
    """Oldest first. Learn from the reference only after checking the prediction."""
    rows,logs,info = result
    table = OrderedDict()
    confirmed = set()
    for k in pairs:
        tag = tags[k]
        before = list(reversed(table))
        previous = table.get(tag,-1)
        guess = previous if policy!=2 or tag in confirmed else -1
        probes = before.index(tag)+1 if tag in table else min(slots,len(before)+1)
        victim = before[-1] if tag not in table and len(before)==slots else -1
        a,b = rows[k]
        left,right = base[k]
        arm = left[9]+2
        if left[2]!=arm+(2-arm)%8:
            raise AssertionError(('fixed reference',k))
        hint,start,limit,ready,target,observed,used,reads,evicted = info[k][12:21]
        if (hint,reads,evicted,observed)!=(guess,probes,victim,arm):
            raise AssertionError(('history',k,info[k][12:21],table))
        work = cost(logs[k])
        if start!=release+probes+SETUP or limit!=min(CAP,max(0,hint-start-1)) or work>limit:
            raise AssertionError(('budget',k))
        if (ready,target)!=(-1,-1) and not (ready==start+work+1<=hint<=target<hint+(2-hint)%8):
            raise AssertionError(('proposal',k))
        take = arm<=target<left[2]
        if (used!=int(take) or a!=(*left[:2],target if take else left[2],*left[3:])
                or b[2]>right[2] or b[3]>right[3] or (not take and b!=right)):
            raise AssertionError(('retirement',k))
        if victim!=-1:
            table.popitem(last=False)
            confirmed.discard(victim)
        if previous==arm:
            confirmed.add(tag)
        else:
            confirmed.discard(tag)
        table[tag] = arm
        if policy:
            table.move_to_end(tag)
        yield dict(tag=tag,context=TAGS[k[:2]],before=before,after=list(reversed(table)),
                   previous=previous,hint=hint,arm=arm,probes=probes,victim=victim,work=work,used=used,
                   target=target,fixed=finish(base[k]),end=finish(rows[k]))


def experiment(validate=None):
    pairs = dict(workloads())
    pause = 2
    base = capture(pairs,pause,-1,3,matrix=True,drain=True)
    if validate:
        validate(base,pause)
    records = []
    for name in ORDERS:
        jobs,tags = order(pairs,name)
        for slots,policy in CONFIGS:
            result = run(jobs,pause,tags,slots,policy,'1000')
            if validate:
                validate(result[0],pause)
            trace = list(audit(jobs,tags,slots,policy,base,result))
            misses = sum(x['previous']==-1 for x in trace)
            stale = [x for x in trace if x['hint'] not in (-1,x['arm'])]
            best = max(range(len(trace)),key=lambda i:trace[i]['fixed']-trace[i]['end'])
            indices = sorted(set(range(12)) | {2799,2800,2801,5599,5600,5601,best})
            records.append(dict(order=name,slots=slots,policy=('FIFO','LRU','Confirmed')[policy],
                misses=misses,skipped=sum(x['hint']==-1 for x in trace)-misses,
                stale=len(stale),evictions=sum(x['victim']!=-1 for x in trace),
                probes=sum(x['probes'] for x in trace),used=sum(x['used'] for x in trace),
                saved=sum(x['fixed']-x['end'] for x in trace),
                work=sum(x['work'] for x in trace),
                wasted=sum(x['work'] for x in stale if not x['used']),
                samples=[dict(trace[i],pair=i+1) for i in indices]))
    return records


def encode(records):
    return json.dumps(records,separators=(',',':'))


if __name__=='__main__':
    if sys.argv[1:]==['--json']:
        print(encode(experiment()))
    else:
        for row in experiment():
            row.pop('samples')
            print(row,flush=True)
