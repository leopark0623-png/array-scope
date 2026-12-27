"""Predict both grants from issue events and the history of each channel."""
from collections import deque
from heapq import heappop, heappush


def validate(peer):
    if (type(peer) is not tuple or len(peer) not in (5, 7, 9, 10) or peer[0] not in ('fixed', 'rr')
            or any(type(n) is not int or not lo <= n <= hi
                   for n, (lo, hi) in zip(peer[1:5], ((1,128),(0,512),(1,256),(0,128))))):
        raise ValueError('invalid peer configuration')
    if len(peer)>=7:
        depth, ready = peer[5:7]
        if (type(depth) is not int or not 1<=depth<=8 or type(ready) is not str
                or len(ready)>32 or '1' not in ready or set(ready)-set('01')):
            raise ValueError('invalid peer window')
    if len(peer)==10 and (peer[9]!='buffer' or peer[7]!='ordered'):
        raise ValueError('buffer requires ordered replies')
    if len(peer)>=9:
        order, pattern = peer[7:9]
        if (order not in ('ordered','tagged','oldest') or type(pattern) is not tuple
                or not 1<=len(pattern)<=32 or pattern[0]!=peer[3]
                or any(type(d) is not int or not 1<=d<=256 for d in pattern)):
            raise ValueError('invalid peer delays')


def predict(issues, cfg, *, storage=False):
    """Yield service, peer, trace return, sink and drain from issue inputs alone."""
    from verify.trace_reader import validate_service
    validate_service(cfg.service)
    validate(cfg.peer)
    mode, count, start, delay, gap = cfg.peer[:5]
    depth, ready = cfg.peer[5:7] or (1, "1")
    order, pattern = cfg.peer[7:9] or ('ordered',(delay,))
    # Schedule by absolute date or by request number. Physical slots and
    # their reuse are deliberately absent from this reference.
    calendar, deadlines, available = [], [], []
    held = -1
    # Count open slots, including those wasted by a fixed schedule.
    slots = [0, 0]
    last = [1, 1]
    losses = [[0, 0], [0, 0]]
    fifo, pending, seen = deque(), [], set()
    grants, replies, delivered = [], {}, []
    releases = []
    extra = int(len(cfg.peer)==10)
    for t, (issue, port) in enumerate(issues):
        def check(ok, message):
            if not ok:
                raise ValueError(f'clock {t} {message}')

        if issue >= 0:
            check(all(tag!=port for tag,_ in fifo) and
                  all(tag!=port for _,tag,_ in pending), 'busy trace tag')
            fifo.append((port,issue))
        due = sorted(item for item in pending if item[0] <= t)
        queued = len(fifo)
        front = fifo[0] if fifo else (-1, -1)
        # Grant k can reuse the reservation of k-depth only after its
        # release. Reconstruct from event dates without a circular queue.
        k = len(grants)
        eligible = start if k<depth else (
            releases[k-depth]+gap+1 if k-depth<len(releases) else t+1)
        offer = k if k<count and t>=eligible else -1
        if order=='oldest':
            while calendar and calendar[0][2]<=t:
                _, seq, date = heappop(calendar)
                heappush(available,(seq,seq,date))
            if held<0 and available:
                held = heappop(available)[1]
            back = held
        else:
            back = calendar[0][1] if calendar and calendar[0][2]<=t else -1
        winners = []
        for ch, (trace_valid, peer_valid) in enumerate(((bool(fifo), offer>=0), (bool(due), back>=0))):
            mask = cfg.service[ch]
            clients = [i for i, valid in enumerate((trace_valid, peer_valid)) if valid]
            winner = -1
            if mask[t % len(mask)] == '1':
                if mode == 'fixed':
                    owner = slots[ch] % 2
                    if owner in clients:
                        winner = owner
                elif clients:
                    winner = min(clients, key=lambda i: i == last[ch])
                slots[ch] += 1
                if winner >= 0:
                    last[ch] = winner
                for i in (0, 1):
                    losses[ch][i] = losses[ch][i]+1 if i in clients and i!=winner else 0
                    check(losses[ch][i] <= 1, 'client skipped twice')
            winners.append(winner)

        q, a = winners
        response = [-1,-1]
        if a==0:
            date, tag, seq = due[0]
            response = [seq, tag]
            pending.remove((date, tag, seq))
        if q==0:
            tag, seq = fifo.popleft()
            pending.append((t+(cfg.retry if seq in seen else cfg.first), tag, seq))
            seen.add(seq)
        elif q==1:
            # Initial eligibility can precede earlier grants.
            since = max(eligible, grants[-1]+1 if grants else 0)
            check(t-since < 2*len(cfg.service[0]), 'request starved')
            grants.append(t)
            date = t+pattern[k%len(pattern)]
            heappush(calendar,(k if order=='ordered' else date,k,date))
            deadlines.append(max(date, deadlines[-1] if deadlines else 0))
        if a==1:
            if order=='oldest':
                seq, held = held, -1
                date = grants[seq]+pattern[seq%len(pattern)]
            else:
                _, seq, date = heappop(calendar)
            check(seq not in replies and date<=t, 'duplicate or premature response')
            check(t-deadlines[seq]<2*depth*len(cfg.service[1]), 'return starved')
            replies[seq] = t
        head = len(delivered) if len(delivered) in replies else -1
        data = int.from_bytes(bytes([165, 0, head, 255-head]), 'big') if head>=0 else 0
        fire = int(head>=0 and ready[t % len(ready)]=='1')
        if fire:
            delivered.append(t)
            bound = deadlines[head]+(depth+extra)*(2*len(cfg.service[1])+len(ready))
            check(t<bound, 'read starved')
        # In-order service lets the release frontier lead the sink by
        # one word at most. At most one reservation can retire per edge.
        if len(releases)<len(delivered)+extra and len(releases) in replies:
            releases.append(t)
        check(0<=len(grants)-len(releases)<=depth, 'live slots')
        live = len(grants)-len(delivered)
        buffered = len(replies)-len(delivered)
        check(0<=buffered<=live<=depth+extra, 'reservation count')
        sink = [head, data, fire, live, buffered]
        if storage and extra:
            owner = len(delivered) if len(releases)>len(delivered) else -1
            word = int.from_bytes(bytes([165,0,owner,255-owner]), 'big') if owner>=0 else 0
            sink.extend([len(releases),owner,word])
        yield ([*front, int(q==0), queued, len(due)],
               [offer, int(q==1), back, int(a==1)], response,
               sink,
               len(delivered)==count and not fifo and not pending and not calendar and not available and held<0)


def replay(job, cfg):
    validate(cfg.peer)
    trace, peer, samples = job['coupled'], job.get('peer'), job.get('service')
    if any(type(x) is not list or len(x) != len(trace) for x in (peer, samples)):
        raise ValueError('incomplete channel samples')
    sink = job.get('peer_sink')
    if len(cfg.peer)>=7:
        if type(sink) is not list or len(sink)!=len(trace):
            raise ValueError('incomplete sink history')
    elif 'peer_sink' in job:
        raise ValueError('unexpected sink history')
    storage = job.get('peer_storage')
    if len(cfg.peer)==10:
        if type(storage) is not list or len(storage)!=len(trace):
            raise ValueError('incomplete storage history')
    elif 'peer_storage' in job:
        raise ValueError('unexpected storage history')
    windows = [[], []]
    end, drained = 0, False
    for t, (s, expected, response, out, drained) in enumerate(
            predict(((r[1],r[2]) for r in trace),cfg,storage=True)):
        def check(ok, message):
            if not ok:
                raise ValueError(f'clock {t} {message}')

        p, service = peer[t], samples[t]
        check(type(p) is list and len(p)==4 and all(type(v) is int for v in p), 'peer sample')
        check(type(service) is list and len(service)==5 and all(type(v) is int for v in service),
              'service sample')
        check(service==s, 'incorrect trace service')
        check(p==expected, 'incorrect peer service')
        check(trace[t][3:5]==response, 'wrong trace response')
        if sink is not None:
            check(type(sink[t]) is list and all(type(v) is int for v in sink[t])
                  and sink[t]==out[:5], 'peer sink')
        if storage is not None:
            check(type(storage[t]) is list and all(type(v) is int for v in storage[t])
                  and storage[t]==out[5:], 'peer storage')
        windows[0].append(str(s[2]))
        windows[1].append(str(int(response[0]>=0)))
        if out[2]:
            end = t+1
    if not drained:
        raise ValueError('unfinished arbitration')
    return tuple(''.join(w) for w in windows), end
