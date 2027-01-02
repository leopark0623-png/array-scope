"""Replay a serial pulse port inside the paired matrix scheduler."""
from pathlib import Path
import json
import sys

from batch_pair import capture
from decision_work import FULL, cost
from drain_sweep import PAUSES, workloads
from grant_pool import CAP
from lookahead import finish
from pulse_phase import run as abstract

PAGE = Path(__file__).resolve().parents[1]/'clocked-pair.html'
PATTERNS = ('1', '10', '1000')


def run(pairs, pause, response='1', limit=FULL, lanes=8, reuse=1, space=57, policy=2, advance=16):
    logs, info = {}, {}
    limits = dict.fromkeys(pairs, limit) if isinstance(limit, int) else limit
    rows = capture(pairs, pause, 0, 7, matrix=True, drain=True, work=(limits, policy, logs),
                   setup=info, advance=advance, pool=space, late=True,
                   phase=(lanes, reuse), response=response)
    return rows, logs, info


def queries(info):
    if len(info)<12 or (len(info)-12)%9:
        raise AssertionError('incomplete port trace')
    return [info[i:i+9] for i in range(12, len(info), 9)]


def predict(job, original, total, pattern, limit=FULL, lanes=8, reuse=1):
    """Replay unstalled query inputs and gaps using direct arithmetic and deadlines."""
    masks = job['read'], job['write'], job['reader_ready']
    anchor = [-1]*3
    prior = now = 0
    expected = []
    for begin, ch, start, count, _, _, stop, _, _ in original:
        if begin<prior or stop<=begin or ch not in range(3) or count<1 or start<0:
            raise AssertionError('invalid request')
        now += begin-prior
        prior = stop
        if now>=limit:
            return expected, limit
        p = len(masks[ch])
        if p<2 or masks[ch].count('1')!=1:
            raise AssertionError('wrong calendar')
        phase = masks[ch].index('1')
        first = start+(phase-start)%p
        result = first+(count-1)*p
        last = anchor[ch]
        mask = p in (2, 4, 8, 16, 32, 64)
        hit = last>=0 and first in (last,last+p)
        scan = now+1+int(mask or reuse)
        offer = scan+(0 if mask or hit else 32//lanes)
        take = next(t for t in range(offer,offer+len(pattern)) if pattern[t%len(pattern)]=='1')
        if take>=limit:
            stage = 1 if limit<scan else 2 if limit<offer else 3
            expected.append((now,ch,start,count,last,offer if offer<limit else -1,limit,-1,stage))
            return expected, limit
        expected.append((now,ch,start,count,last,offer,take+1,result,-1))
        if reuse and not mask:
            anchor[ch] = result
        now = take+1
    return expected, min(limit,now+total-prior)


def experiment(validate=None):
    pairs = dict(workloads())
    stats = [[0]*6 for _ in range(1+len(PATTERNS))]
    cases = [None]*len(PATTERNS)
    for pause in PAUSES:
        fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
        ref, logs, info = abstract(pairs,pause,8,1,FULL)
        if validate:
            validate(pairs,pause,0,ref)
        free, base, inputs = run(pairs,pause)
        if free!=ref:
            raise AssertionError('unbounded launch changed')
        demands = {k:[cost(logs[k])] for k in pairs}
        traces = {}
        for k in pairs:
            original = queries(inputs[k])
            traces[k] = original
            writes = info[k][15]
            if (inputs[k][:12]!=info[k][:12] or len(original)!=info[k][11] or
                    cost(base[k])!=cost(logs[k])+2*len(original)-writes):
                raise AssertionError(('handshake cost', k))
        for i, pattern in enumerate(PATTERNS,1):
            rows, clipped, reports = run(pairs,pause,pattern,CAP)
            for k, (_, job) in pairs.items():
                original, total = traces[k], cost(base[k])
                full, need = predict(job,original,total,pattern)
                if i==1 and (original!=full or need!=total):
                    raise AssertionError(('unstalled timing', k))
                target, paid = (full,need) if need<=CAP else predict(job,original,total,pattern,CAP)
                got = queries(reports[k])
                if got!=target or cost(clipped[k])!=paid or reports[k][11]!=sum(q[7]>=0 for q in got):
                    raise AssertionError(('query prefix', k, pattern))
                if rows[k]!=(ref[k] if need<=CAP else fixed[k]):
                    raise AssertionError(('transfer schedule', k, pattern))
                demands[k].append(need)
                stats[i][3] += sum(q[6]-q[5]-int(q[7]>=0) for q in got if q[5]>=0)
                stats[i][4] += int(bool(got and got[-1][8]>=0))
                stats[i][5] += int(bool(got and got[-1][8]==3 and got[-1][5]>=0))
        for k, times in demands.items():
            before, after = finish(fixed[k]), finish(ref[k])
            gain = before-after
            if gain<0:
                raise AssertionError('finish regression')
            for i, need in enumerate(times):
                stats[i][0] += gain if need<=CAP else 0
                stats[i][1] += int(need>CAP)
                stats[i][2] += min(need,CAP)
                if i and times[i-1]<=CAP<need and gain>0:
                    if cases[i-1] is None or cases[i-1][0]<gain:
                        cases[i-1] = [gain,pause,k,times,before,after]
    return decorate(dict(pairs=len(pairs)*len(PAUSES),stats=stats,cases=cases))


def decorate(data):
    pairs = dict(workloads())
    records = []
    for gain,pause,key,times,before,after in data['cases']:
        k = (*key[:2],tuple(key[2]),*key[3:6],tuple(map(tuple,key[6])))
        sample = {k:pairs[k]}
        group = []
        for pattern,need in zip(PATTERNS,times[1:]):
            rows,logs,info = run(sample,pause,pattern)
            if cost(logs[k])!=need or finish(rows[k])!=after or before-after!=gain:
                raise AssertionError('unreproducible example')
            group.append(queries(info[k]))
        records.append(group)
    data['records'] = records
    return data


def sync(data,write=False):
    tag = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text().split(tag)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+tag+payload+'</script>'+end)
    elif saved!=payload:
        raise AssertionError('stale clocked data')


if __name__=='__main__':
    data = experiment()
    print(json.dumps(data))
    if '--write' in sys.argv:
        sync(data,True)
