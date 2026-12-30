"""Audit the shared bank return port by issue time and full generation ID."""
from .edges import require


def audit(run, channel):
    link = run.get('return_path')
    if not isinstance(link,dict) or 'credits' not in link:
        require(all('collect' not in e for e in run['trace']), 'unexpected collection')
    steps = []
    for index,key in enumerate(('latency_step','latency_step2')):
        if key not in run:
            continue
        step = run[key]
        require(isinstance(link,dict) and 'credits' not in link and
                type(step) is dict and set(step)=={'clock','shift'} and
                type(step['clock']) is int and 0<=step['clock']<=10**9 and
                type(step['shift']) is int, 'invalid latency step')
        require(index==len(steps) and (not steps or steps[-1]['clock']<step['clock']),
                'missing or unordered latency step')
        steps.append(step)
    restart = run.get('response_reset')
    if 'response_reset' in run:
        require(type(restart) is int and restart>0 and run.get('reset_at')==0 and
                isinstance(link,dict) and 'credits' not in link, 'invalid response reset')
    if 'retirement' in run:
        require(restart is not None, 'retirement without response reset')
    if link is None:
        require(all('stale' not in e for e in run['trace']), 'stale reply on local link')
        return
    require(channel and isinstance(link, dict) and link.get('policy') in ('drain','tagged'),
            'invalid return policy')
    latency = link.get('latency')
    require(type(latency) is list and 1 <= len(latency) <= 64 and
            all(type(v) is int and 1 <= v <= 64 for v in latency),'invalid latency')
    require(all(0<=s['shift']<len(latency) for s in steps),'invalid latency rotation')
    mask = channel['mask']
    require(type(mask) is str and 1<=len(mask)<=64 and set(mask)<={'0','1'} and
            '1' in mask, 'invalid response mask')
    if 'credits' in link:
        from .dual import audit as dual_audit
        require(link['credits']==2 and channel['mode']=='elastic', 'invalid credit count')
        return dual_audit(run,link,mask)
    slots = 1 if link['policy']=='drain' else 2
    outstanding, arrivals = {}, {}
    peak = epoch = 0
    drop = -1
    for t, row in enumerate(run['trace']):
        expected = {}
        if row['phase']=='reset':
            require(not row.get('grants'), 'grant during reset')
            issued = next(iter(outstanding),-1)
            if restart is None:
                require(not epoch and t==run['reset_at'],'invalid reset')
            elif epoch==0:
                require(t==0 and not outstanding, 'missing cold reset')
            else:
                require(epoch==1 and t==restart and issued>=0 and
                        issued==run.get('aborted_issue'), 'wrong interrupted issue')
            if restart is None or epoch:
                require(run.get('cancelled',{}).get('issued')==issued, 'wrong cancellation')
            epoch += 1
        elif outstanding:
            due, issued = min((arrivals[x],x) for x in outstanding)
            if due<=t:
                owner, values = outstanding[issued]
                ready = mask[t%len(mask)]=='1'
                key = 'response' if owner==epoch else 'stale'
                expected[key] = dict(ready=ready,issued=issued,lanes=values)
                if ready:
                    require(restart is None or epoch==2, 'reset after response acceptance')
                    del outstanding[issued], arrivals[issued]
                    if owner!=epoch:
                        drop = t
        require({k:row[k] for k in ('response','stale') if k in row}==expected,
                f'wrong return at clock {t}')
        if row.get('grants'):
            require(len(outstanding)<slots and all(job!=epoch for job,_ in outstanding.values()),
                    'occupied response slot')
            # Latch the due clock at the grant, including a same-edge refill.
            offset = sum(s['shift'] for s in steps if s['clock']<=t)
            arrivals[t] = t + latency[(t+offset)%len(latency)]
            outstanding[t] = epoch, [[g[0],g[3]] for g in row['grants']]
            peak = max(peak,len(outstanding))
    require(restart is None or epoch==2, 'missing response reset')
    require(all(job!=epoch for job,_ in outstanding.values()),'active packet at completion')
    require(link==dict(policy=link['policy'],latency=latency,drop=drop,peak=peak,
                       outstanding=next(iter(outstanding),-1),
                       payload_bytes=slots*2*min(run['size'],run['banking']['count'])),
            'incorrect link totals')

    if 'retirement' in run:
        check_retirement(run, outstanding, arrivals, mask)


def check_retirement(run, outstanding, arrivals, mask):
    """After commit no new packets enter. Reserve the first eligible READY slot."""
    tail = run['retirement']
    require(type(tail) is dict and set(tail)=={'quiet_cycle','edges'} and
            type(tail['quiet_cycle']) is int and type(tail['edges']) is list,
            'invalid retirement record')
    end = len(run['trace'])
    last = run['trace'][-1]
    require(last['phase']=='commit' and last.get('ready') is True and
            last.get('visible')==2 and run['transaction']['commit_cycle']==end-1 and
            run['stats']['cycles']==end, 'invalid publication boundary')
    if not outstanding:
        require(tail==dict(quiet_cycle=end-1,edges=[]), 'unexpected retirement')
        return
    issue, (owner, lanes) = next(iter(outstanding.items()))
    require(owner==1 and issue==run['aborted_issue'], 'wrong tail owner')
    first = max(end,arrivals[issue])
    phase = first%len(mask)
    quiet = first+(mask[phase:]+mask[:phase]).index('1')
    require(tail['quiet_cycle']==quiet and len(tail['edges'])==quiet+1-end,
            'wrong retirement length')
    for t,row in enumerate(tail['edges'],end):
        expected = dict(cycle=t,visible=2,ready=mask[t%len(mask)]=='1')
        if t>=first:
            expected.update(issued=issue,lanes=lanes)
        require(row==expected and type(row['ready']) is bool and
                type(row['cycle']) is int and type(row['visible']) is int,
                f'wrong retirement at clock {t}')


def reservation(link, mask, issued, start, *, origin=0):
    """Plan the obsolete packet's first free service slot, relative to origin."""
    if not link:
        return None
    lat = link['latency']
    times = lat[origin%len(lat):]+lat[:origin%len(lat)]
    if link.get('credits')==2:
        ids = link['aborted'] if start else []
        blocked = set()
        if 'tags' in link and start:
            # The ownership audit has checked every abort and discard.
            retired = {i for i,t in link['drops'] if t < start}
            ids = [i for i in ids if i < start and i not in retired]
            cuts = link['resets']
            epoch = sum(t < start for t in cuts)
            blocked = {i-origin for i in ids if (epoch-sum(t < i for t in cuts)) % link['tags']==0}
        old = sorted((i+lat[i%len(lat)]-origin,i-origin) for i in ids)
        return dict(times=times,policy=link['policy'],credits=2,old=old,cursor=start-origin,
                    blocked=blocked)
    old = dict(times=times,policy=link['policy'],due=-1,release=-1)
    if issued>=0:
        due = issued+lat[issued%len(lat)]
        first = max(due,start)
        offset = first%len(mask)
        old.update(due=due-origin,release=first-origin+(mask+mask).index('1',offset)-offset)
    return old
