"""Replay pulse reduction costs while holding all other grant choices fixed."""
from pathlib import Path
from random import Random
import json
import sys

from batch_pair import capture
from decision_work import FULL, cost
from drain_sweep import workloads, PAUSES
from grant_pool import CAP, holdout
from hybrid_grant import mixed, fresh, run as priced
from lookahead import finish

PAGE = Path(__file__).resolve().parents[1]/'pulse-phase.html'
LANES = (1,2,4,8)


def run(pairs,pause,lanes=8,reuse=1,limit=CAP,space=57,policy=2,advance=16):
    logs,info = {},{}
    limits = dict.fromkeys(pairs,limit) if isinstance(limit,int) else limit
    rows = capture(pairs,pause,0,7,matrix=True,drain=True,work=(limits,policy,logs),
                   setup=info,advance=advance,pool=space,late=True,phase=(lanes,reuse))
    return rows,logs,info


def pulses():
    rng = Random(318)
    def pulse():
        n = rng.choice((3,4,5,7,8,9,15,16,17,31,32,33,63,64))
        i = rng.randrange(n)
        return '0'*i+'1'+'0'*(n-i-1)
    for k,(a,b) in mixed():
        r,w,u = pulse(),pulse(),pulse()
        yield (*k[:3],r,w,u,k[6]),(a,dict(b,read=r,write=w,reader_ready=u))


def units(base,counts,lanes,reuse):
    # Base already includes one unit per pulse. A miss with reuse
    # performs an extra lookup. Masked periods never touch state.
    mask,fold,local,writes = counts
    return base+fold*(32//lanes-1+reuse)+writes


def measure(pairs,pauses,validate=None):
    stats = [[[0]*5 for reuse in (0,1)] for lanes in LANES]
    traffic = [[0]*4 for _ in range(2)]
    extremes = [[None,None] for w in LANES]
    for pause in pauses:
        fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
        ref,base,desc = priced(pairs,pause,2,limit=FULL)
        if validate:
            validate(pairs,pause,0,ref)
        trials = [run(pairs,pause,8,r,FULL) for r in (0,1)]
        if validate:
            clipped = [run(pairs,pause,8,r) for r in (0,1)]
        for k in pairs:
            before,after = finish(fixed[k]),finish(ref[k])
            gain = before-after
            if gain<0:
                raise AssertionError('negative gain')
            times = []
            for r,(rows,logs,info) in enumerate(trials):
                counts = info[k][12:]
                if rows[k]!=ref[k] or info[k][:12]!=desc[k] or sum(counts[:3])!=desc[k][11]:
                    raise AssertionError(('unrestricted',k))
                if not r and any(counts[2:]):
                    raise AssertionError('stateless writes')
                for j,x in enumerate(counts):
                    traffic[r][j] += x
                due = [units(cost(base[k]),counts,w,r) for w in LANES]
                times.append(due)
                if due[-1]!=cost(logs[k]):
                    raise AssertionError(('cost',k))
                if validate:
                    actual,trace,_ = clipped[r]
                    expected = fixed[k] if due[-1]>CAP else ref[k]
                    if actual[k]!=expected or cost(trace[k])!=min(due[-1],CAP):
                        raise AssertionError(('cutoff',k))
            for j,(a,b) in enumerate(zip(*times)):
                for r,t in enumerate((a,b)):
                    v = stats[j][r]
                    v[0] += gain if t<=CAP else 0
                    v[1] += min(t,CAP)
                    v[2] += int(t>CAP)
                    v[3] += int(gain>0 and t<=CAP<times[1-r][j])
                    v[4] += t
                if gain and (a<=CAP)!=(b<=CAP):
                    idx = int(a<=CAP)
                    if extremes[j][idx] is None or gain>extremes[j][idx][0]:
                        extremes[j][idx] = [gain,pause,k,a,b,after,before]
    return dict(pairs=len(pairs)*len(pauses),stats=stats,traffic=traffic,cases=extremes)


def experiment(validate=None):
    return [measure(dict(source()),pauses,validate) for source,pauses in
            ((workloads,PAUSES),(holdout,(3,)),(fresh,(5,)),(mixed,(7,)),(pulses,(4,)))]


def sync(data,write=False):
    tag = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(tag)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+tag+payload+'</script>'+end,encoding='utf8')
    elif saved!=payload:
        raise AssertionError('stale pulse data')


if __name__=='__main__':
    data = experiment()
    print(json.dumps(data))
    sync(data,'--write' in sys.argv)
