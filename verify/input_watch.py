"""Check mesh inputs against the workload and the accepted bank responses."""
from .edges import require
from .return_path import audit as port_audit


def frames(job, size):
    """Scatter each operand into its injection diagonal in a clipped snake tile."""
    a,b = job
    k = len(b)
    tile = 0
    for i in range(0,len(a),size):
        cols = list(range(0,len(b[0]),size))
        if (i//size)%2:
            cols.reverse()
        for j in cols:
            rows = a[i:i+size]
            width = min(size,len(b[0])-j)
            wave = [{} for _ in range(k+len(rows)+width-2)]
            for q,row in enumerate(b):
                for r,values in enumerate(rows):
                    wave[q+r][r] = [q,values[q]]
                for c,value in enumerate(row[j:j+width]):
                    wave[q+c][size+c] = [q,value]
            for step,lanes in enumerate(wave):
                yield tile,step,lanes
            tile += 1


def audit(run, original, replacement, reset, *, exact=False, labels=False):
    """Validate the online summary, then report exact issue mismatches separately."""
    port_audit(run,run['responses'])
    d = run['size']
    trace = run['trace']
    require(run['reset_at']==reset,'unexpected reset setting')
    job = original
    expected = frames(job,d)
    taps = iter(run['boundary'])
    pending = {}
    counts = dict(advances=0,tokens=0,data_errors=0,source_errors=0,bad_lanes=0,first=None)
    if labels:
        exact = True
        counts['lane_errors'] = 0
    if exact:
        counts['issue_slots'] = 2*d
    mismatches = []
    for t,e in enumerate(trace):
        require(e['cycle']==t and (e['phase']=='reset')==(t==reset),'wrong clock or reset')
        if t==reset:
            job = replacement or original
            expected = frames(job,d)
            pending.clear()
            continue
        reply = e.get('response')
        if reply and reply['ready']:
            for lane,value in reply['lanes']:
                require(lane not in pending,'duplicate delivery')
                pending[lane] = (value,reply['issued'])
        if e['phase'] not in ('mac','stall'):
            continue
        tap = next(taps,None)
        require(tap is not None and tap['cycle']==t,'missing input sample')
        pairs,issues = tap['lanes'],tap['issued']
        require(len(pairs)==len(issues)==2*d and all(type(n) is int for n in issues)
                and all(len(v)==2 and all(type(n) is int for n in v) for v in pairs),
                'invalid lane format')
        if labels:
            ids = tap.get('source_lanes')
            require(isinstance(ids,list) and len(ids)==2*d and all(type(i) is int for i in ids),
                    'invalid source lanes')
        if e['phase']=='stall':
            require(not labels or ids==[-1]*(2*d),'hold retained source lanes')
            require(pairs==[[-1,0]]*(2*d) and issues==[-1]*(2*d),'hold consumed inputs')
            continue
        frame = next(expected,None)
        require(frame is not None,'extra advance')
        tile,step,lanes = frame
        require((tile,step)==(e['tile'],e['step']),'unexpected wave position')
        require(set(lanes)==set(pending),'incomplete operand delivery')
        counts['advances'] += 1
        counts['tokens'] += len(lanes)
        for lane,(pair,issue) in enumerate(zip(pairs,issues)):
            want = lanes.get(lane,[-1,0])
            value,origin = pending.get(lane,(0,-1))
            require(value==want[1],'incorrect bank value')
            if origin!=issue:
                mismatches.append((t,lane,origin,issue))
            data = pair[0]!=want[0] or (lane in lanes and pair[1]!=want[1])
            source = issue!=-1 if lane not in lanes else not (0<=issue<t and (t<reset or issue>reset))
            source = source or (exact and issue!=origin)
            counts['data_errors'] += data
            counts['source_errors'] += source
            routed = labels and ids[lane]!=(lane if lane in pending else -1)
            if labels:
                counts['lane_errors'] += routed
            if data or source or routed:
                counts['bad_lanes'] += 1
                if counts['first'] is None:
                    counts['first'] = dict(cycle=t,generation=int(t>reset),tile=tile,step=step,
                                           lane=lane,expected=want,observed=pair,issued=issue)
                    if exact:
                        counts['first']['expected_issue'] = origin
                    if labels:
                        counts['first']['source_lane'] = ids[lane]
        pending.clear()
    require(not pending and next(expected,None) is None and next(taps,None) is None,
            'incomplete sweep or extra tap')
    require(counts==run['input_watch'],'input monitor disagreement')
    return mismatches
