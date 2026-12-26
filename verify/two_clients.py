"""Predict both grants from issue events and the history of each channel."""
from collections import deque
from heapq import heappop, heappush


def validate(peer):
    if (type(peer) is not tuple or len(peer) not in (5, 7, 9) or peer[0] not in ('fixed', 'rr')
            or any(type(n) is not int or not lo <= n <= hi
                   for n, (lo, hi) in zip(peer[1:5], ((1,128),(0,512),(1,256),(0,128))))):
        raise ValueError('invalid peer configuration')
    if len(peer)>=7:
        depth, ready = peer[5:7]
        if (type(depth) is not int or not 1<=depth<=8 or type(ready) is not str
                or len(ready)>32 or '1' not in ready or set(ready)-set('01')):
            raise ValueError('invalid peer window')
    if len(peer)==9:
        order, pattern = peer[7:]
        if (order not in ('ordered','tagged','oldest') or type(pattern) is not tuple
                or not 1<=len(pattern)<=32 or pattern[0]!=peer[3]
                or any(type(d) is not int or not 1<=d<=256 for d in pattern)):
            raise ValueError('invalid peer delays')


def replay(job, cfg):
    from verify.trace_reader import validate_service
    validate_service(cfg.service)
    validate(cfg.peer)
    mode, count, start, delay, gap = cfg.peer[:5]
    depth, ready = cfg.peer[5:7] or (1, "1")
    order, pattern = cfg.peer[7:] or ('ordered',(delay,))
    # Schedule by absolute date or by request number. Physical slots and
    # their reuse are deliberately absent from this reference.
    calendar, deadlines, available = [], [], []
    held = -1
    trace, peer, samples = job['coupled'], job.get('peer'), job.get('service')
    if any(type(x) is not list or len(x) != len(trace) for x in (peer, samples)):
        raise ValueError('incomplete channel samples')
    # Histories contain one winner per open slot, including wasted slots.
    slots = [[], []]
    last = [1, 1]
    losses = [[0, 0], [0, 0]]
    windows = [[], []]
    fifo, pending, seen = deque(), [], set()
    sink = job.get('peer_sink')
    if len(cfg.peer)>=7:
        if type(sink) is not list or len(sink)!=len(trace):
            raise ValueError('incomplete sink history')
    elif 'peer_sink' in job:
        raise ValueError('unexpected sink history')
    grants, replies, delivered = [], {}, []
    for t, (r, p, service) in enumerate(zip(trace, peer, samples, strict=True)):
        def check(ok, message):
            if not ok:
                raise ValueError(f'clock {t} {message}')

        check(type(p) is list and len(p)==4 and all(type(v) is int for v in p), 'peer sample')
        check(type(service) is list and len(service)==5 and all(type(v) is int for v in service),
              'service sample')
        if r[1] >= 0:
            fifo.append((r[2], r[1]))
        due = sorted(item for item in pending if item[0] <= t)
        front = fifo[0] if fifo else (-1, -1)
        # Grant k can reuse the reservation of k-depth only after its
        # delivery. Reconstruct from event dates without a circular queue.
        k = len(grants)
        eligible = start if k<depth else (
            delivered[k-depth]+gap+1 if k-depth<len(delivered) else t+1)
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
                    owner = len(slots[ch]) % 2
                    if owner in clients:
                        winner = owner
                elif clients:
                    winner = min(clients, key=lambda i: i == last[ch])
                slots[ch].append(winner)
                if winner >= 0:
                    last[ch] = winner
                for i in (0, 1):
                    losses[ch][i] = losses[ch][i]+1 if i in clients and i!=winner else 0
                    check(losses[ch][i] <= 1, 'client skipped twice')
            windows[ch].append('1' if winner==0 else '0')
            winners.append(winner)

        q, a = winners
        check(service == [*front, int(q==0), len(fifo), len(due)], 'incorrect trace service')
        check(p == [offer, int(q==1), back, int(a==1)], 'incorrect peer service')
        if a==0:
            date, tag, seq = due[0]
            check(r[3:5] == [seq, tag], 'wrong trace response')
            pending.remove((date, tag, seq))
        else:
            check(r[3:5] == [-1,-1], 'unexpected trace response')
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
            bound = deadlines[head]+depth*(2*len(cfg.service[1])+len(ready))
            check(t<bound, 'read starved')
        live = len(grants)-len(delivered)
        buffered = len(replies)-len(delivered)
        check(0<=buffered<=live<=depth, 'reservation count')
        if sink is not None:
            check(type(sink[t]) is list and all(type(v) is int for v in sink[t])
                  and sink[t]==[head, data, fire, live, buffered], 'peer sink')
    if len(delivered)!=count or fifo or pending or calendar or available or held>=0:
        raise ValueError('unfinished arbitration')
    return tuple(''.join(w) for w in windows), delivered[-1]+1
