"""Event calendar for the fixed eight-job, single-outstanding peer experiment."""


def finish(start, phase, resets, masks):
    """Return joint and peer clocks for validated sweep inputs.

    The calendar retains ID order for equal due dates. A younger first
    read granted 20 clocks after a retry can share its due date.
    """
    request, response = masks
    def opening(mask, earliest):
        pos = earliest % len(mask)
        return earliest + (mask*2).index('1',pos) - pos

    # A queued transaction has its issue edge and latency. An accepted
    # transaction has a reply deadline instead. Epochs determine ownership.
    queued, due, returned = [], [], set()
    peer_request, peer_due, peer_end = start, None, None
    peer_left = 8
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
            dates.append(next_edge+(phase-next_edge)%5)
        if queued or peer_request is not None:
            dates.append(opening(request,next_edge if queued else max(next_edge,peer_request)))
        if due or peer_due is not None:
            earliest = min([d[0] for d in due]+([] if peer_due is None else [peer_due]))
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
        if sent in returned and t%5==phase:
            returned.remove(sent)
            live.remove(sent)
            sent += 1
        if response[t%4]=='1':
            trace = due and min(due)[0]<=t
            peer = peer_due is not None and peer_due<=t
            if peer and (not trace or last_reply=='trace'):
                last_reply = 'peer'
                peer_left -= 1
                peer_due = None
                if peer_left:
                    peer_request = t+1
                else:
                    peer_end = t+1
            elif trace:
                last_reply = 'trace'
                item = min(due)
                due.remove(item)
                if item[2]==epoch:
                    returned.add(item[3])
        if written<8 and written-sent<6 and t>=5+7*written+slip:
            slip = t-5-7*written
            written += 1
        seq = sent+len(live)
        if not reset and len(busy)<2 and len(live)<2 and seq<written:
            queued.append((32 if seq<frontier else 12,int(0 in busy),epoch,seq))
            frontier = max(frontier,seq+1)
        if request[t%3]=='1':
            peer = peer_request is not None and peer_request<=t
            if peer and (not queued or last_request=='trace'):
                last_request = 'peer'
                peer_request = None
                peer_due = t+5
            elif queued:
                last_request = 'trace'
                delay,tag,owner,seq = queued.pop(0)
                due.append((t+delay,tag,owner,seq))
    return max(92+slip,t+1),peer_end
