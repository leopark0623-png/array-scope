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
    """Schedule a two-ID, two-credit, eager reader and a full-word sink."""
    local = tuple(local)
    if (not local or type(cycles) is not int
            or any(type(t) is not int or not 0 <= t < cycles for t in local)
            or any(a >= b for a,b in zip(local, local[1:]))):
        raise ValueError('invalid installation edges')
    if (any(type(n) is not int or not 1 <= n <= 256
            for n in (cfg.words, cfg.first, cfg.retry))
            or type(cfg.stage) is not int or cfg.stage != 0
            or type(cfg.reader_tags) is not int or cfg.reader_tags != 2 or cfg.recovery != 'eager'
            or cfg.guard_until is not None or cfg.allow_edge is not None
            or cfg.peer is not None or cfg.keep_head or cfg.keep_slots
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
    # outstanding IDs survive a reset. The live sequence interval is
    # [len(deliveries), cursor), including returned but unconsumed data.
    pending = {}
    returned = set()
    epoch = cursor = high_water = slip = 0
    t = -1
    while len(deliveries) < len(local) or pending:
        sent, written = len(deliveries), len(writes)
        dates = []
        if epoch < len(resets):
            dates.append(resets[epoch])
        if written < len(local) and written - sent < cfg.words:
            dates.append(max(t+1, local[written]+slip))
        if cursor < min(written, sent+2) and len(pending) < 2:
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
            cursor = sent
            returned.clear()
        if sent in returned and cfg.ready[t % len(cfg.ready)] == '1':
            returned.remove(sent)
            deliveries.append(t)
            sent += 1

        # The retiring ID is still busy at the issue decision on this edge.
        free = sorted({0, 1} - pending.keys())
        if pending and due <= t and response[t % len(response)] == '1':
            del pending[tag]
            replies.append((t, seq, tag, int(owner != epoch)))
            if owner == epoch:
                returned.add(seq)
        if written < len(local) and written - sent < cfg.words and local[written]+slip <= t:
            writes.append(t)
            slip = t-local[written]
            written += 1
        if not reset and free and cursor < min(written, sent+2):
            grant = opening(request, max(t, grants[-1]+1 if grants else 0))
            grants.append(grant)
            issues.append((t, cursor, free[0]))
            delay = cfg.retry if cursor < high_water else cfg.first
            pending[free[0]] = (grant+delay, free[0], epoch, cursor)
            cursor += 1
            high_water = max(high_water, cursor)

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
