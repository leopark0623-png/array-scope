"""Predict direct-ring timing by jumping between events, without a C++ trace."""
from dataclasses import dataclass, replace

from verify.split_k import schedule
from verify.trace_reader import validate_service


@dataclass(frozen=True)
class Timing:
    writes: tuple
    issues: tuple
    grants: tuple
    replies: tuple
    deliveries: tuple
    holds: int
    publish: int
    joint: int


def predict(local, cycles, cfg):
    """Schedule an eager two-credit reader and a full-word sink."""
    local = tuple(local)
    if (not local or type(cycles) is not int
            or any(type(t) is not int or not 0 <= t < cycles for t in local)
            or any(a >= b for a,b in zip(local, local[1:]))):
        raise ValueError('invalid installation edges')
    if (any(type(n) is not int or not 1 <= n <= 256
            for n in (cfg.words, cfg.first, cfg.retry))
            or type(cfg.stage) is not int or cfg.stage != 0
            or type(cfg.reader_tags) is not int or not 2 <= cfg.reader_tags <= 4 or cfg.recovery != 'eager'
            or cfg.guard_until is not None or cfg.allow_edge is not None
            or cfg.peer is not None or type(cfg.keep_head) is not bool
            or type(cfg.keep_slots) is not bool or (cfg.keep_slots and not cfg.keep_head)
            or (cfg.keep_head and cfg.sink_bits is None)
            or (cfg.sink_bits is not None and (type(cfg.sink_bits) is not int or cfg.sink_bits != 32))
            or type(cfg.resets) is not tuple):
        raise ValueError('unsupported reader')
    resets = schedule(cfg.resets)
    service = ('1', '1') if cfg.service is None else cfg.service
    validate_service(service)
    validate_service((cfg.ready, '1'))
    request, response = service

    def opening(mask, start):
        phase = start % len(mask)
        return start + (mask*2).index('1', phase) - phase

    writes, issues, grants, replies, deliveries = [], [], [], [], []
    # Physical IDs survive cancellation. A retained younger reply may
    # leave a hole at the head, so a count alone cannot identify the target.
    ids = set(range(cfg.reader_tags))
    pending = {}
    returned = set()
    epoch = high_water = slip = 0

    def target():
        live = returned.union(s for _,_,owner,s in pending.values() if owner == epoch)
        if len(live) == 2:
            return None
        head = len(deliveries)
        return head + int(head in live)

    t = -1
    while len(deliveries) < len(local) or pending:
        sent, written = len(deliveries), len(writes)
        dates = []
        if epoch < len(resets):
            dates.append(resets[epoch])
        if written < len(local) and written - sent < cfg.words:
            dates.append(max(t+1, local[written]+slip))
        cursor = target()
        if cursor is not None and cursor < written and len(pending) < len(ids):
            dates.append(t+1)
        if sent in returned:
            dates.append(opening(cfg.ready, t+1))
        if pending:
            due, tag, owner, seq = min(pending.values())
            dates.append(opening(response, max(t+1, due)))
        t = min(dates)

        reset = epoch < len(resets) and t == resets[epoch]
        if reset:
            epoch += 1
            if not cfg.keep_slots:
                returned.intersection_update({sent} if cfg.keep_head else set())
        if sent in returned and cfg.ready[t % len(cfg.ready)] == '1':
            returned.remove(sent)
            deliveries.append(t)
            sent += 1

        # The retiring ID is still busy at the issue decision on this edge.
        free = sorted(ids - pending.keys())
        if pending and due <= t and response[t % len(response)] == '1':
            del pending[tag]
            replies.append((t, seq, tag, int(owner != epoch)))
            if owner == epoch:
                returned.add(seq)
        if written < len(local) and written - sent < cfg.words and local[written]+slip <= t:
            writes.append(t)
            slip = t-local[written]
            written += 1
        cursor = target()
        if not reset and free and cursor is not None and cursor < written:
            grant = opening(request, max(t, grants[-1]+1 if grants else 0))
            grants.append(grant)
            issues.append((t, cursor, free[0]))
            delay = cfg.retry if cursor < high_water else cfg.first
            pending[free[0]] = (grant+delay, free[0], epoch, cursor)
            high_water = max(high_water, cursor+1)

    publish = cycles+slip
    return Timing(tuple(writes), tuple(issues), tuple(grants), tuple(replies),
                  tuple(deliveries), slip, publish, max(publish, t+1))


def required_words(local, cycles, cfg):
    """Size a direct ring from the first run with no address reuse."""
    local = tuple(local)
    if not 1 <= len(local) <= 256:
        raise ValueError('expected 1 to 256 installations')
    full = predict(local, cycles, replace(cfg, words=len(local)))
    sent = peak = 0
    for i, edge in enumerate(local):
        while sent < i and full.deliveries[sent] <= edge:
            sent += 1
        peak = max(peak, i+1-sent)
    return peak


def feasible(timings, deadline):
    """Return all feasible depths in ascending order, retaining any holes."""
    if type(deadline) is not int or deadline <= 0:
        raise ValueError('expected a positive clock count')
    return tuple(i for i, run in enumerate(timings, 1) if run.joint <= deadline)
