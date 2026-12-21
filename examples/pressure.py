"""Match read identities across schedules and partition retry time by port use."""
from collections import Counter
import json
from cap_search import FULL, finish, search
from disturbance import ROOT, WAITS, DEADLINE, capture, read
from replay_repairs import load


def identity(e):
    return e['generation'],e['target'],e['panel'],e['offset'],len(e['data'])//2


def transfers(run):
    out = {}
    for e in run['trace']:
        if 'input' in e:
            e = dict(e['input'],cycle=e['cycle'],generation=e['generation'],early=True)
        if read(e):
            key = identity(e)
            if key in out:
                raise ValueError('duplicate transfer')
            out[key] = e
    return out


def match(reference,run):
    actual = transfers(run)
    if actual.keys()!=reference.keys():
        raise ValueError('missing, split or extra transfer')
    if any(e['data']!=reference[k]['data'] for k,e in actual.items()):
        raise ValueError('read payload changed')
    return actual


def parts(run):
    # Only charge the retry after its fixed wait. Compute spans are fixed.
    frames = [e for e in run['trace'] if e['generation']==2]
    counts = Counter(e['phase'] for e in frames)
    last = next(e['cycle'] for e in reversed(frames) if e['panel']=='C' and e['ready'])
    if (counts['stall']+counts['mac']!=20 or counts['store']<80 or
        len(frames)!=20+sum(counts[p] for p in ('load','drain','store','commit','wait')) or
        last+1+counts['commit']!=len(run['trace'])):
        raise ValueError('retry accounting mismatch')
    return [counts['load'],counts['drain'],counts['store']-80,counts['commit']-1]


def trial(binary,c,ref,plan,prior_refs=None):
    key = c['key']
    clean = capture(binary,key,repeat=6,caps=plan)
    reads = match(ref,clean)
    start = c['reset']+1+WAITS[c['index']]
    cap = plan[c['index']] if plan else FULL
    if (clean['observation']['index']!=c['index'] or clean['reset_at']!=c['reset'] or
        len(clean['trace'])!=finish(cap,start,*key,-1) or len(clean['trace'])>DEADLINE):
        raise ValueError('unexpected clean result')
    records = []
    prior = []
    events = {e[0]:e for e in c['events']}
    if set(events)!={e['cycle'] for e in ref.values()}:
        raise ValueError('wrong target set')
    for ident,original in ref.items():
        gen = ident[0]
        if gen!=2 and prior_refs is None:
            continue
        event = events[original['cycle']]
        beat = reads[ident]
        tick = beat['cycle']
        run = capture(binary,key,tick,repeat=6,caps=plan)
        trace = run['trace']
        # A changed reset can cancel a different update prefetch. Match
        # disturbed prior jobs against that same disturbance without caps.
        comparison = ref if gen==2 else prior_refs[ident]
        release = match(comparison,run)[ident]['cycle']
        if (release<=tick or trace[:tick]!=clean['trace'][:tick] or
            run['observation']['index']!=c['index'] or run['reset_at']!=event[2] or
            len(trace)!=finish(cap,event[2]+1+WAITS[c['index']],*key,len(records) if gen==2 else -1)):
            raise ValueError((key,tick,'decision or timing mismatch'))
        if gen==2:
            if not plan and len(trace)!=event[5]:
                raise ValueError('old result changed')
            records.append([tick,release,int(beat['early']),*parts(run)])
        else:
            prior.append((event[5],len(trace)))
    return [parts(clean),records],prior


def collect(binary,full=False):
    cases = load('disturbance','study')['cases']
    plans = search(cases)
    rows = []
    prior = [[],[]]
    changed = Counter()
    for c in cases:
        ref = transfers(capture(binary,c['key'],repeat=6))
        labels = [list(k[1:4]) for k in ref if k[0]==2]
        prior_refs = {}
        if full:
            for ident,e in ref.items():
                if ident[0]==2:
                    continue
                old = capture(binary,c['key'],e['cycle'],repeat=6)
                prev = transfers(old)
                if ident not in prev:
                    raise ValueError('prior target was cancelled')
                prior_refs[ident] = prev
                changed['removed'] += len(ref.keys()-prev.keys())
                changed['added'] += len(prev.keys()-ref.keys())
        outcomes = []
        for i,plan in enumerate([None,*plans]):
            result,pairs = trial(binary,c,ref,plan,prior_refs if full and i>0 else None)
            outcomes.append(result)
            if pairs:
                prior[i-1].extend(pairs)
        rows.append(dict(key=c['key'],addr=c['index'],start=c['reset']+1+WAITS[c['index']],
                         trials=outcomes))
        if len(labels)!=17:
            raise ValueError('invalid target labels')
        if len(rows)==1:
            order = labels
        elif labels!=order:
            raise ValueError('target order changed')
    if full:
        print('Update traffic changes relative to clean runs',dict(changed))
        for pairs,expected in zip(prior,[(123,44,0),(111,56,0)]):
            metrics = (sum(y>DEADLINE for x,y in pairs),sum(x>DEADLINE>=y for x,y in pairs),
                       sum(x<=DEADLINE<y for x,y in pairs))
            if len(pairs)!=2170 or metrics!=expected:
                raise ValueError(metrics)
            print('Earlier denials, late/recovered/new',metrics)
    return dict(labels=order,plans=plans,rows=rows)


def outputs(binary):
    yield 'pressure.js','const pressure = '+json.dumps(collect(binary),separators=(',',':'))+';\n'


if __name__=='__main__':
    result = collect(ROOT/'build/arrayscope',True)
    if load('pressure','pressure')!=json.loads(json.dumps(result)):
        raise ValueError('fixture mismatch')
    print('Matched 1020 retry denials across three schedules and 2170 earlier denials per new policy.')
