"""Replay the two-copy controller using only bus events and retirement order."""
from verify.diagnose import integers, require


def audit(job, slots, victim='younger'):
    """Compare post-edge IDs. Stale replies free slots but never create clean hits."""
    require(type(slots) is int and 1<=slots<=32,'invalid slot count')
    require(victim in ('older','younger'),'invalid victim')
    replies = {r[0]:r for r in job['returns']}
    require(len(replies)==len(job['returns']),'duplicate response edge')
    trace = job.get('occupancy_log')
    require(isinstance(trace,list),'missing occupancy')
    pending, saved, used = {}, [], set()
    serial = cursor = generation = peak = evictions = 0
    for t,event in enumerate(job['events']):
        op,_,pos,_,fire = event[:5]
        issue = op in ('R','W') and fire
        reset = op=='X'
        hit = op in ('K','Y')
        if not (reset or issue or hit or t in replies):
            continue
        if reset:
            require(t not in replies, 'reply on reset')
            generation += 1
            saved.clear()
        # Read a pre-edge hit before admitting this edge's reply.
        if hit:
            if op=='K':
                matches = [item for item in saved if item[1]==pos]
                require(len(matches)==1,'unavailable retained word')
                saved.remove(matches[0])
            else:
                ids = [tag for tag,entry in pending.items() if entry==('W',pos,generation)]
                require(len(ids)==1,'unavailable pending word')
                used.add(ids[0])
        if t in replies:
            _,tag,kind,address,stale,_,_ = replies.pop(t)
            require(tag in pending,'unknown response')
            cmd,word,owner = pending.pop(tag)
            require((cmd,word,owner!=generation)==(kind,address,stale),'misrouted response')
            if cmd=='W' and not stale and tag not in used and len(saved)<2:
                saved.append((tag,word))
            used.discard(tag)
        if issue:
            if op=='W':
                saved = [item for item in saved if item[1]!=pos]
            pending[serial] = op,pos,generation
            serial += 1
            if len(saved)+len(pending)>slots:
                require(saved,'overcommitted queue')
                saved.pop(0 if victim=='older' else -1)
                evictions += 1
        count = len(pending)+len(saved)
        require(count<=slots,'too many payloads')
        peak = max(peak,count)
        ids = [tag for tag,_ in saved]+[-1]*(2-len(saved))
        require(cursor<len(trace) and integers(trace[cursor]) and
                trace[cursor]==[t,len(pending),*ids,slots], f'wrong occupancy at edge {t}')
        cursor += 1
    require(not pending and not replies and cursor==len(trace) and serial==job['completed'],
            'incomplete history')
    return peak,evictions
