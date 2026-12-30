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
    paired = 'response_resets' in run
    cuts = run.get('response_resets',[restart])
    issues = run.get('aborted_issues',[run.get('aborted_issue')])
    if paired:
        require('response_reset' not in run and 'aborted_issue' not in run and
                run.get('reset_at')==0 and isinstance(link,dict) and 'credits' not in link and
                link.get('policy')=='tagged' and 'retirement' in run and
                run.get('refill_after') in ('first','all') and
                type(cuts) is list and type(issues) is list and len(cuts)==len(issues)==2 and
                all(type(x) is int for x in cuts+issues) and
                0<issues[0]<cuts[0]<issues[1]<cuts[1], 'invalid reset pair')
    else:
        require('aborted_issues' not in run and 'refill_after' not in run,'unexpected pair')
    registered = 'registered_free' in run
    if registered:
        free = run['registered_free']
        require(paired and type(free) is dict and set(free)=={'eligible'} and
                type(free['eligible']) is int, 'invalid registered slot record')
    if 'retirement' in run:
        require(paired or restart is not None, 'retirement without response reset')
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
    drops = []
    monitored = paired or restart is not None
    eligible = None
    for t, row in enumerate(run['trace']):
        # Observe the start of each edge, before any discard. Count only
        # obsolete owners, so elastic reuse of live lanes remains legal.
        if registered and epoch==3 and eligible is None:
            old_count = sum(owner!=epoch for owner,_ in outstanding.values())
            if old_count <= int(run['refill_after']=='first'):
                eligible = t
        expected = {}
        if row['phase']=='reset':
            require(not row.get('grants'), 'grant during reset')
            issued = next(iter(outstanding),-1)
            if not monitored:
                require(not epoch and t==run['reset_at'],'invalid reset')
            elif epoch==0:
                require(t==0 and not outstanding, 'missing cold reset')
            else:
                active = [key for key,(owner,_) in outstanding.items() if owner==epoch]
                require(epoch<=len(cuts) and t==cuts[epoch-1] and active==[issues[epoch-1]],
                        'wrong interrupted issue')
                issued = active[0]
            if not monitored or epoch==len(cuts):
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
                    require(not monitored or owner!=epoch or epoch>len(cuts), 'reset after response acceptance')
                    del outstanding[issued], arrivals[issued]
                    if owner!=epoch:
                        drop = t
                        drops.append([issued,t])
        require({k:row[k] for k in ('response','stale') if k in row}==expected,
                f'wrong return at clock {t}')
        if row.get('grants'):
            if registered and epoch==3:
                require(eligible is not None,'grant before registered free signal')
            if paired and epoch==3 and run['refill_after']=='all':
                require(not outstanding, 'early refill before drain')
            require(len(outstanding)<slots and all(job!=epoch for job,_ in outstanding.values()),
                    'occupied response slot')
            # Latch the due clock at the grant, including a same-edge refill.
            offset = sum(s['shift'] for s in steps if s['clock']<=t)
            arrivals[t] = t + latency[(t+offset)%len(latency)]
            outstanding[t] = epoch, [[g[0],g[3]] for g in row['grants']]
            peak = max(peak,len(outstanding))
    require(not monitored or epoch==len(cuts)+1, 'missing response reset')
    require(all(job!=epoch for job,_ in outstanding.values()),'active packet at completion')
    if registered:
        require(free['eligible']==eligible,'wrong registered eligibility')
    require(len(outstanding)<=1, 'multiple returns at commit')
    extra = dict(drops=drops) if paired else {}
    require(link==dict(**extra,policy=link['policy'],latency=latency,drop=drop,peak=peak,
                       outstanding=next(iter(outstanding),-1),
                       payload_bytes=slots*2*min(run['size'],run['banking']['count'])),
            'incorrect link totals')

    if 'retirement' in run:
        check_retirement(run, outstanding, arrivals, mask, issues)


def check_retirement(run, outstanding, arrivals, mask, issues):
    """After commit no new packets enter. Reserve the first eligible READY slot."""
    tail = run['retirement']
    require(type(tail) is dict and set(tail)=={'quiet_cycle','edges'} and
            type(tail['quiet_cycle']) is int and type(tail['edges']) is list,
            'invalid retirement record')
    end = len(run['trace'])
    generation = len(issues)+1
    last = run['trace'][-1]
    require(last['phase']=='commit' and last.get('ready') is True and
            last.get('visible')==generation and run['transaction']['commit_cycle']==end-1 and
            run['stats']['cycles']==end, 'invalid publication boundary')
    if not outstanding:
        require(tail==dict(quiet_cycle=end-1,edges=[]), 'unexpected retirement')
        return
    issue, (owner, lanes) = next(iter(outstanding.items()))
    require(1<=owner<generation and issue==issues[owner-1], 'wrong tail owner')
    first = max(end,arrivals[issue])
    phase = first%len(mask)
    quiet = first+(mask[phase:]+mask[:phase]).index('1')
    require(tail['quiet_cycle']==quiet and len(tail['edges'])==quiet+1-end,
            'wrong retirement length')
    for t,row in enumerate(tail['edges'],end):
        expected = dict(cycle=t,visible=generation,ready=mask[t%len(mask)]=='1')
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
