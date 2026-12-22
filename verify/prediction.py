"""Infer decisions from physical slot events without reading the latency table."""
from .edges import require


def decisions(run):
    start,period = run.get('predict_from'),run.get('probe_every')
    require(type(start) is int and 0<=start<=10**9 and
            type(period) is int and period in (0,4),'invalid predictor configuration')
    attempts = run.get('issue_audit')
    require(type(attempts) is list and all(type(a) is list and len(a)==6 and
            type(a[0]) is int for a in attempts),'invalid audit')
    eligible = {a[0] for a in attempts if a[-1] in ('issue','defer')}
    transfers = {}
    outstanding = {}
    for tick,action,tag,slot,*_ in run['wire']:
        key = tag,slot
        if action=='issue':
            outstanding[key] = tick
        elif action in ('drop','take'):
            require(key in outstanding,'unmatched wire transfer')
            issued = outstanding.pop(key)
            if action=='take' and issued>=start:
                transfers[tick] = issued

    samples = [0,0]
    count = 0
    forced = False
    for tick,event in enumerate(run['trace']):
        if event['phase']=='reset':
            samples = [0,0]
            count,forced = 0,False
            continue
        if tick in transfers:
            issued = transfers[tick]
            samples[issued&1] = min(tick-issued,7)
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
