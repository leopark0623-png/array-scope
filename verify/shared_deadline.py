"""Event calendar for the fixed eight-job, bounded peer experiment."""


def finish(start, phase, resets, masks, depth=1, *, delays=None, pause=-1, log=None, duration=1, extra=False, second=None, stretch=False, onset=None):
    """Return joint and peer clocks for validated sweep inputs.

    The calendar retains ID order for equal due dates. A younger first
    read granted 20 clocks after a retry can share its due date.
    """
    if type(stretch) is not bool or type(phase) is not int or not 0 <= phase < 5:
        raise ValueError('invalid trace clock')
    if onset is not None and (stretch or type(onset) is not int or not 1 <= onset <= 254):
        raise ValueError('expected one inserted low edge')
    gap = 41 if stretch else onset
    # Delay the first opening on or after the gap by one clock.
    # All subsequent openings retain the five-clock spacing.
    def next_pulse(edge):
        first = edge + (phase-edge)%5
        if gap is None or first < gap:
            return first
        earliest = max(edge, gap+1)
        return earliest + (phase+1-earliest)%5

    if type(depth) is not int or depth not in (1,2):
        raise ValueError('unsupported peer depth')
    if delays is None:
        delays = (5,)*8
    elif (type(delays) is not tuple or len(delays)!=8
          or any(type(v) is not int or v not in (5,6) for v in delays)):
        raise ValueError('expected eight five- or six-clock delays')
    if type(pause) is not int or not -1<=pause<=7:
        raise ValueError('invalid stall position')
    if type(duration) is not int or not 1<=duration<=3 or type(extra) is not bool:
        raise ValueError('invalid receiver settings')
    holds = {pause:duration}
    if second is not None:
        if (type(second) is not tuple or len(second)!=2 or
                any(type(x) is not int for x in second) or
                not 0<=pause<second[0]<8 or not 1<=second[1]<=3-duration):
            raise ValueError('expected a later word and at most three blocked clocks')
        holds[second[0]] = second[1]
    if log is not None:
        log.update(grants=[],returns=[],accepted=[],deliveries=[])
    request, response = masks
    def opening(mask, earliest):
        pos = earliest % len(mask)
        return earliest + (mask*2).index('1',pos) - pos

    # A queued transaction has its issue edge and latency. An accepted
    # transaction has a reply deadline instead. Epochs determine ownership.
    queued, due, returned = [], [], set()
    peer_due, peer_end = [], None
    peer_left = 8
    buffered = []
    last_request = last_reply = 'peer'
    epoch = written = sent = slip = frontier = 0
    t = -1
    while sent<8 or queued or due or peer_left:
        next_edge = t+1
        dates = []
        if epoch<len(resets):
            dates.append(resets[epoch])
        if written<8 and written-sent<6:
            dates.append(max(next_edge,5+7*written+slip))
        if sent in returned:
            dates.append(next_pulse(next_edge))
        # A response frees capacity starting on the following edge.
        # Only the count before retirement can enable a request today.
        outstanding = len(peer_due)+len(buffered)
        # The oldest returned word may be outside the reservation pool.
        reserved = outstanding-int(extra and bool(buffered))
        can_send = outstanding<peer_left and reserved<depth
        if buffered:
            dates.append(max(next_edge,buffered[0]))
        if queued or can_send:
            dates.append(opening(request,next_edge if queued else max(next_edge,start)))
        if due or peer_due:
            earliest = min([d[0] for d in due]+peer_due)
            dates.append(opening(response,max(next_edge,earliest)))
        busy = {v[1] for v in queued+due}
        live = returned | {v[3] for v in queued+due if v[2]==epoch}
        if len(busy)<2 and len(live)<2 and sent+len(live)<written:
            dates.append(next_edge)
        t = min(dates)
        reset = epoch<len(resets) and t==resets[epoch]
        if reset:
            epoch += 1
            returned.intersection_update({sent})
            live = returned.copy()
        if sent in returned and t==next_pulse(t):
            if log is not None:
                log['deliveries'].append(t)
            returned.remove(sent)
            live.remove(sent)
            sent += 1
        if response[t%4]=='1':
            trace = due and min(due)[0]<=t
            peer = peer_due and peer_due[0]<=t
            if peer and (not trace or last_reply=='trace'):
                last_reply = 'peer'
                peer_due.pop(0)
                index = 8-peer_left+len(buffered)
                # Queue acceptance dates. The next word can first be offered
                # one edge after its predecessor, even if it returned earlier.
                offer = max(t,buffered[-1]+1) if buffered else t
                buffered.append(offer+holds.get(index,0))
                if log is not None:
                    log['returns'].append(t)
            elif trace:
                last_reply = 'trace'
                item = min(due)
                due.remove(item)
                if item[2]==epoch:
                    returned.add(item[3])
        if buffered and buffered[0]<=t:
            peer_left -= 1
            buffered.pop(0)
            if log is not None:
                log['accepted'].append(t)
            if not peer_left:
                peer_end = t+1
        if written<8 and written-sent<6 and t>=5+7*written+slip:
            slip = t-5-7*written
            written += 1
        seq = sent+len(live)
        if not reset and len(busy)<2 and len(live)<2 and seq<written:
            queued.append((32 if seq<frontier else 12,int(0 in busy),epoch,seq))
            frontier = max(frontier,seq+1)
        if request[t%3]=='1':
            peer = can_send and start<=t
            if peer and (not queued or last_request=='trace'):
                last_request = 'peer'
                # Number granted = number retired + current occupancy.
                index = 8-peer_left+len(peer_due)+len(buffered)
                if log is not None:
                    log['grants'].append(t)
                peer_due.append(t+delays[index])
            elif queued:
                last_request = 'trace'
                delay,tag,owner,seq = queued.pop(0)
                due.append((t+delay,tag,owner,seq))
    return max(92+slip,t+1),peer_end
