"""Infer decisions from physical slot events without reading the latency table."""
from .edges import require
from .wire import identical


def flight_bounds(run):
    """Carry a separate minimum due time for each outstanding address.

    Only first presentations constrain order. Drops and live transfers
    compete for service. Reset consumes an edge without clearing the bus.
    """
    resets = {t for t,e in enumerate(run['trace']) if e['phase']=='reset'}
    floor = {}
    launched = {}
    result = {}
    last = -1
    for t,act,tag,slot,*_ in run['wire']:
        key = tag,slot
        if act=='issue':
            launched[key] = t
            floor[t] = t+1
        elif act in ('hold','hold-old','take','drop'):
            i = launched[key]
            if i not in result:
                # Last awake edge before this offer that had no response.
                edge = t-1
                while edge>last and edge in resets:
                    edge -= 1
                if edge>last:
                    for j in floor:
                        floor[j] = max(floor[j],edge+1)
                # Enumerate candidate ages, testing the arbiter against
                # every rival at its latest possible due time.
                rivals = [(j+64,j) for j in floor if j!=i]
                ages = [a for a in range(1,65) if floor[i]<=i+a<=t
                        and all((i+a,i)<r for r in rivals)]
                require(ages,'impossible reply order')
                result[i] = ages[0],ages[-1]
                for j in floor:
                    if j!=i:
                        floor[j] = max(floor[j],i+ages[0]+int(j<i))
            if act in ('take','drop'):
                del launched[key],floor[i]
            last = t
    return result


def decisions(run):
    start,period = run.get('predict_from'),run.get('probe_every')
    require(type(start) is int and 0<=start<=10**9 and
            type(period) is int and period in (0,4),'invalid predictor configuration')
    attempts = run.get('issue_audit')
    require(type(attempts) is list and all(type(a) is list and len(a)==6 and
            type(a[0]) is int for a in attempts),'invalid audit')
    eligible = {a[0] for a in attempts if a[-1] in ('issue','defer')}
    mode = run.get('sample_at','accept')
    require(mode in ('offer','clear','range') or 'sample_at' not in run,'invalid sample mode')
    limit = run.get('max_age')
    require('max_age' not in run or (mode=='range' and type(limit) is int
            and 1<=limit<=64),'invalid age limit')
    refresh = run.get('refresh_budget',0)
    remaining = refresh
    require('refresh_budget' not in run or (type(refresh) is int
            and 1<=refresh<=512 and mode=='range'
            and not period and not limit),'invalid refresh configuration')
    expiry = [0,0]
    bounds = flight_bounds(run) if mode=='range' else {}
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
                if mode=='range':
                    low,high = bounds[issued]
                    audit.append([tick,issued,low,high])
                    transfers[tick] = issued,(min(7,low),min(7,high))
                else:
                    audit.append([tick,issued,sample])
                    if sample:
                        transfers[tick] = issued,(sample,sample)
    if mode!='accept':
        require(identical(audit,run.get('training')),'wrong training sample')
    else:
        require('training' not in run,'unexpected training samples')

    samples = [(0,0),(0,0)]
    count = 0
    forced = False
    recent = []
    last = [-1,-1]
    for tick,event in enumerate(run['trace']):
        if event['phase']=='reset':
            samples = [(0,0),(0,0)]
            remaining = refresh
            recent.clear()
            last = [-1,-1]
            count,forced = 0,False
            continue
        if tick in transfers:
            issued,value = transfers[tick]
            if limit:
                expiry[issued&1] = issued+limit
            if refresh:
                p = issued%2
                rise = min(last)>=0 and issued>max(last) and value[0]-samples[p][1]>=2
                recent.append((p,rise))
                last[p] = issued
            samples[issued&1] = value
        if tick not in eligible or tick<start:
            continue
        if limit:
            for parity in range(2):
                if tick>expiry[parity]:
                    samples[parity] = (0,0)
        current,other = samples[tick%2][0],samples[1-tick%2][1]
        # Only the final consecutive group of replies since the last
        # opportunity can still request the opposite phase.
        explore = False
        for phase,rise in reversed(recent):
            if phase!=tick%2:
                break
            explore |= rise
        recent.clear()
        action = 'issue'
        if forced:
            forced = False
            action = 'forced'
        elif min(current,other)>0 and current-other>=2:
            count += 1
            if period and count%period==0:
                action = 'probe'
            else:
                forced = True
                action = 'defer'
        elif explore and remaining:
            remaining -= 1
            forced = True
            action = 'refresh'
        yield tick,current,other,action
