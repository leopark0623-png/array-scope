"""Predict both grants from issue events and the history of each channel."""
from collections import deque


def validate(peer):
    if (type(peer) is not tuple or len(peer) != 5 or peer[0] not in ('fixed', 'rr')
            or any(type(n) is not int or not lo <= n <= hi
                   for n, (lo, hi) in zip(peer[1:], ((1,128),(0,512),(1,256),(0,128))))):
        raise ValueError('invalid peer configuration')


def replay(job, cfg):
    from verify.trace_reader import validate_service
    validate_service(cfg.service)
    validate(cfg.peer)
    mode, count, start, delay, gap = cfg.peer
    trace, peer, samples = job['coupled'], job.get('peer'), job.get('service')
    if any(type(x) is not list or len(x) != len(trace) for x in (peer, samples)):
        raise ValueError('incomplete channel samples')
    # Histories contain one winner per open slot, including wasted slots.
    slots = [[], []]
    last = [1, 1]
    losses = [[0, 0], [0, 0]]
    windows = [[], []]
    fifo, pending, seen = deque(), [], set()
    grants, replies = [], []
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
        eligible = start if not replies else replies[-1]+gap+1
        offer = len(grants) if len(grants)==len(replies)<count and t>=eligible else -1
        back = len(replies) if len(grants)>len(replies) and t>=grants[-1]+delay else -1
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
            grants.append(t)
        if a==1:
            replies.append(t)
    if len(replies)!=count or fifo or pending:
        raise ValueError('unfinished arbitration')
    return tuple(''.join(w) for w in windows), replies[-1]+1
