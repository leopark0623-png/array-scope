"""Check ownership from observed events without predicting the issue schedule."""


def audit(job, cfg):
    if not cfg.keep_head or not cfg.sink_bits:
        raise ValueError('expected live sink')
    # A cancelled ID stays in physical but leaves the set of live owners.
    physical, live, stored = {}, set(), set()
    sent = written = accepted = 0
    changes = []
    deadline = None
    # After the last reset, budget one full delay for old IDs to drain,
    # one for the head, arbitration on both and one period per transfer.
    limit = 2*(max(cfg.first, cfg.retry)+cfg.reader_tags+1) + 32//cfg.sink_bits*len(cfg.ready)
    if cfg.service is not None:
        # Each physical ID can block one opportunity at each port.
        # With a second client, at most one open slot in two is lost.
        turns = 2 if cfg.peer is not None else 1
        limit += 2*turns*cfg.reader_tags*sum(map(len, cfg.service))
    for t, (r, b) in enumerate(zip(job['coupled'], job['beats'], strict=True)):
        def check(condition, message):
            if not condition:
                raise ValueError(f'clock {t} {message}')

        reset, issue, tag, reply, port, stale, offer = r[:7]
        check(reset == int(t in cfg.resets), 'unexpected reset')
        if reset:
            live.clear()
            if not cfg.keep_slots:
                stored.intersection_update({sent})
            deadline = None
        check(offer == (sent if sent in stored else -1), 'incorrect head')
        if b[3]:
            accepted += cfg.sink_bits//8
            if b[2]:
                check(sent in stored, 'missing delivery')
                stored.remove(sent)
                sent += 1
                deadline = None
        check(sent == r[8] == accepted//4, 'premature release')
        if issue >= 0:
            check(not reset and tag not in physical and 0 <= tag < cfg.reader_tags,
                  'unavailable ID')
        if reply >= 0:
            check(physical.pop(port, None) == reply and stale == int(port not in live),
                  'wrong reply generation')
            if not stale:
                live.remove(port)
                check(reply not in stored and r[14] == reply, 'duplicate or aliased reply')
                stored.add(reply)
        if r[12] >= 0:
            check(r[12] == written and written-sent < cfg.words, 'ring overwrite')
            written += 1
        check(written == r[13], 'append count')
        pending = {physical[i] for i in live}
        if issue >= 0:
            check(issue not in stored | pending, 'duplicate reservation')
            check(issue == sent or sent in stored | pending, 'skipped older word')
            live.add(tag)
            physical[tag] = issue
            pending.add(issue)
        owners = stored | pending
        check(len(owners) == len(stored)+len(live) == r[10] <= 2 and len(stored) == r[9],
              'slot balance')
        check(all(sent <= i < min(written, sent+2) for i in owners), 'outside window')
        if written > sent and deadline is None:
            deadline = t+limit
        check(deadline is None or t < deadline, 'head made no progress')
        if reset or issue >= 0 or reply >= 0 or b[3] or t == 0:
            changes.append(dict(t=t, issue=issue, reply=reply, stale=stale,
                                stored=sorted(stored), pending=sorted(pending),
                                cancelled=sorted(physical.keys()-live), accepted=accepted,
                                sent=sent))
    if physical or stored or sent != written or not sent:
        raise ValueError('incomplete run')
    return changes
