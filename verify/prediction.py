"""Infer decisions from physical slot events without reading the latency table."""
from .edges import require
from .wire import identical


def decisions(run):
    start,period = run.get('predict_from'),run.get('probe_every')
    require(type(start) is int and 0<=start<=10**9 and
            type(period) is int and period in (0,4),'invalid predictor configuration')
    attempts = run.get('issue_audit')
    require(type(attempts) is list and all(type(a) is list and len(a)==6 and
            type(a[0]) is int for a in attempts),'invalid audit')
    eligible = {a[0] for a in attempts if a[-1] in ('issue','defer')}
    mode = run.get('sample_at','accept')
    require(mode in ('offer','clear') or 'sample_at' not in run,'invalid sample mode')
    seen = {}
    occupied = set()
    transfers = {}
    audit = []
    outstanding = {}
    for tick,action,tag,slot,*_ in run['wire']:
        key = tag,slot
        if action=='issue':
            outstanding[key] = tick
        elif action in ('hold','take','drop'):
            require(key in outstanding,'unmatched wire response')
            issued = outstanding[key]
            first = seen.setdefault(issued,tick)
            if action=='hold':
                continue
            occupied.add(tick)
            del outstanding[key]
            if action=='take' and issued>=start:
                sample = min(7,(tick if mode=='accept' else first)-issued)
                if mode=='clear' and first-1 in occupied and first-1!=issued:
                    sample = 0
                audit.append([tick,issued,sample])
                if sample:
                    transfers[tick] = issued,sample
    if mode!='accept':
        require(identical(audit,run.get('training')),'wrong training sample')
    else:
        require('training' not in run,'unexpected training samples')

    samples = [0,0]
    count = 0
    forced = False
    for tick,event in enumerate(run['trace']):
        if event['phase']=='reset':
            samples = [0,0]
            count,forced = 0,False
            continue
        if tick in transfers:
            issued,value = transfers[tick]
            samples[issued&1] = value
        if tick not in eligible or tick<start:
            continue
        current,other = samples[tick%2],samples[1-tick%2]
        action = 'issue'
        if forced:
            forced = False
            action = 'forced'
        elif min(samples)>0 and current-other>=2:
            count += 1
            if period and count%period==0:
                action = 'probe'
            else:
                forced = True
                action = 'defer'
        yield tick,current,other,action
