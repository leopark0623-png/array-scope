"""Audit physical tag lifetimes using occupancy integrals and event dates."""


def transactions(job, cfg):
    req, ret = cfg.service
    if cfg.peer is not None:
        from verify.two_clients import replay
        (req, ret), _ = replay(job, cfg)
    opened, queued, due, seen = {}, [], {}, set()
    rows = []
    occupancy = [0, 0, 0]
    for t, (r, s) in enumerate(zip(job['coupled'], job['service'], strict=True)):
        def check(ok, msg):
            if not ok:
                raise ValueError(f'clock {t} {msg}')

        # Request and return ports use independent calendars. A tag can
        # retire on this edge and be reused from the following edge.
        issue, tag, reply, port, stale = r[1:6]
        if issue >= 0:
            check(tag not in opened and 0 <= tag < cfg.reader_tags, 'busy tag')
            opened[tag] = [issue, tag, t]
            queued.append(tag)
        waiting = [i for i, date in due.items() if date <= t]
        check(s[3:] == [len(queued), len(waiting)], 'queue count')
        head = queued[0] if queued else -1
        fire = bool(queued) and req[t % len(req)] == '1'
        check(s[:3] == [head, opened[head][0] if queued else -1, int(fire)], 'held request')
        if fire:
            seq = opened[head][0]
            delay = cfg.retry if seq in seen else cfg.first
            seen.add(seq)
            due[head] = t + delay
            opened[head].extend([t, t+delay])
            queued.pop(0)
        take = bool(waiting) and ret[t % len(ret)] == '1'
        check((reply >= 0) == take, 'return opportunity')
        if take:
            check(port == min(waiting, key=lambda i: (due[i], i)), 'return owner')
            record = opened.pop(port)
            check(record[0] == reply, 'return sequence')
            check(stale == int(any(record[2] < edge <= t for edge in cfg.resets)), 'reset interval')
            rows.append(record+[t, stale])
            del due[port]
        # Post-edge population equals the integral of half-open intervals.
        occupancy[0] += len(queued)
        occupancy[1] += sum(d > t for d in due.values())
        occupancy[2] += sum(d <= t for d in due.values())
    if opened or queued or due or not rows:
        raise ValueError('outstanding request')
    costs = [sum(row[k+1]-row[k] for row in rows) for k in (2, 3, 4)]
    if occupancy != costs:
        raise ValueError('tag time imbalance')
    return dict(rows=sorted(rows, key=lambda row: row[2]), costs=costs)
