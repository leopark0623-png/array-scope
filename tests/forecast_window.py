"""Measure how much decision work fits before a previously observed arm edge."""
from collections import Counter
from pathlib import Path
import json
import sys

from batch_pair import capture
from clocked_pair import CAP, PAUSES, cost, finish, predict, queries, run as unrestricted, workloads

PAGE = Path(__file__).resolve().parents[1]/'forecast-window.html'
SETUP = 16
PATTERNS = ('1','1000')


def train():
    # A completed fixed-grid calibration per first-stream configuration.
    # Use the same scalar successor for all calibration runs.
    first = {}
    for k,(a,b) in workloads():
        first.setdefault(k[:2],a)
    sentinel = next(workloads())[1][1]
    probes = {k:(a,sentinel) for k,a in first.items()}
    rows = capture(probes,0,-1,3,matrix=True,drain=True)
    return {k:v[0][9]+2 for k,v in rows.items()}


def run(pairs,pause,windows,pattern='1',cap=CAP):
    logs,info = {},{}
    limits = dict.fromkeys(pairs,cap)
    rows = capture(pairs,pause,0,7,matrix=True,drain=True,work=(limits,2,logs),
                   setup=info,advance=SETUP,pool=57,late=True,phase=(8,1),
                   response=pattern,windows=windows)
    return rows,logs,info


def shift(bits,start):
    i = start%len(bits)
    return bits[i:]+bits[:i]


def experiment(validate=None):
    hints = train()
    pairs = dict(workloads())
    hist = [[Counter() for _ in pat] for pat in PATTERNS]
    separate = [0,0]
    examples = [None,None]
    for pause in PAUSES:
        fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
        free,logs,meta = unrestricted(pairs,pause)
        if validate:
            validate(pairs,pause,0,free)
        windows = {k:(hints[k[:2]],0) for k in pairs}
        for i,pat in enumerate(PATTERNS):
            if validate:
                actual,events,info = run(pairs,pause,windows,pat)
            for k,(_,job) in pairs.items():
                hint = hints[k[:2]]
                if fixed[k][0][9]+2!=hint:
                    raise AssertionError('calibration drift')
                original = queries(meta[k])
                total = cost(logs[k])
                before,after = finish(fixed[k]),finish(free[k])
                gain = before-after
                if gain<0:
                    raise AssertionError('regression')
                for offset,counts in enumerate(hist[i]):
                    bits = shift(pat,SETUP+offset)
                    full,need = predict(job,original,total,bits)
                    # Each offset is a residue class of descriptor releases.
                    # Increasing release by one full period leaves demand unchanged.
                    counts[hint,need,gain] += 1
                    if offset:
                        continue
                    if need<=CAP:
                        separate[i] += gain
                    budget = min(CAP,hint-SETUP-1)
                    fits = need<=budget
                    if validate:
                        expected,paid = predict(job,original,total,bits,budget)
                        if actual[k]!=(free[k] if fits else fixed[k]):
                            raise AssertionError(('wrong publication',k))
                        target = free[k][0][2] if fits and free[k][0][2]<fixed[k][0][2] else -1
                        ready = SETUP+need+1 if target>=0 else -1
                        timing = (hint,SETUP,budget,ready,target,hint,int(target>=0))
                        if info[k][12:19]!=timing or cost(events[k])!=paid:
                            raise AssertionError(('timing',k,info[k][12:19],timing))
                        if queries(info[k][:12]+info[k][19:])!=expected:
                            raise AssertionError(('port prefix',k))
                    if not i and gain and need<=CAP:
                        idx = int(not fits)
                        if examples[idx] is None or gain>examples[idx][0]:
                            examples[idx] = [gain,pause,k,hint,need,before,after]
    return dict(pairs=len(pairs)*len(PAUSES),separate=separate,examples=examples,
                hist=[[[[*k,n] for k,n in sorted(c.items())] for c in group] for group in hist])


def score(data,i,release):
    group = data['hist'][i]
    saved = missed = wins = 0
    for hint,need,gain,n in group[release%len(group)]:
        if need<=min(CAP,max(0,hint-release-SETUP-1)):
            saved += gain*n
            wins += n*int(gain>0)
        else:
            missed += n
    return [saved,wins,missed]


def compact(data):
    """Group jobs by the last possible release in each ready phase."""
    groups = []
    for patterns in data['hist']:
        bins = []
        for rows in patterns:
            deadlines = {}
            for hint,need,gain,n in rows:
                if not need:
                    if gain:
                        raise AssertionError('zero-cost launch')
                    continue
                last = hint-SETUP-1-need if need<=CAP else -1
                entry = deadlines.setdefault(max(-1,last),[0,0,0])
                entry[0] += n
                entry[1] += gain*n
                entry[2] += n*int(gain>0)
            bins.append([[k,*v] for k,v in sorted(deadlines.items())])
        groups.append(bins)
    examples = []
    jobs = dict(workloads())
    for gain,pause,key,hint,need,before,after in data['examples']:
        k = (*key[:2],tuple(key[2]),*key[3:6],tuple(map(tuple,key[6])))
        _,logs,info = unrestricted({k:jobs[k]},pause)
        costs = [predict(jobs[k][1],queries(info[k]),cost(logs[k]),shift('1000',i))[1]
                 for i in range(4)]
        examples.append([hint,before,after,[[need],costs]])
    return dict(pairs=data['pairs'],separate=data['separate'],examples=examples,bins=groups)


def sync(data,write=False):
    data = compact(data)
    tag = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text().split(tag)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+tag+payload+'</script>'+end)
    elif saved!=payload:
        raise AssertionError('stale window data')


if __name__=='__main__':
    result = experiment()
    for i,pat in enumerate(PATTERNS):
        print(pat,result['separate'][i],[(r,score(result,i,r)) for r in (0,64,128,192,256,320)])
    print(result['examples'])
    if '--write' in sys.argv:
        sync(result,True)
