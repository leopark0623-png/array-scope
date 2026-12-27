"""Streaming watchdog for eager, two-tag, drop-on-reset byte sinks."""
from verify.peer_audit import integer
from verify.trace_reader import validate_service
from verify.two_clients import validate
from verify.sink_probes import sample


def opening(mask, start, number):
    """Absolute edge of the nth open slot at or after start."""
    phase = start % len(mask)
    offsets = [i for i, bit in enumerate(mask[phase:]+mask[:phase]) if bit == '1']
    periods, i = divmod(number-1, len(offsets))
    return start + periods*len(mask) + offsets[i]


class Watch:
    """Start at power-on. Inspect status after any contiguous capture prefix.

    'pending' means the capture is inconclusive. A 'clear' prefix can still
    be followed by another reset. A protocol error or timeout is sticky.
    """
    def __init__(self, cfg):
        validate_service(cfg.service)
        validate(cfg.peer)
        validate_service((cfg.ready, '1'))
        if (cfg.reader_tags != 2 or cfg.keep_head or cfg.keep_slots or cfg.sink_bits != 8
                or cfg.recovery != 'eager' or cfg.guard_until is not None
                or cfg.allow_edge is not None
                or any(type(x) != int or not 1 <= x <= 256 for x in (cfg.first,cfg.retry))):
            raise ValueError('requires two tags, byte sink, eager retry and drop on reset')
        self.cfg = cfg
        self.edge = 0
        self.position = 0
        self.origin = self.deadline = self.alarm = None
        self.status = 'clear'
        self.had_reset = False
        self.held = None

    def limit(self, reset, *, direct=False, retired=False):
        req, ret = self.cfg.service
        issue = reset + 1
        # Fixed arbitration can waste a peer slot even when the peer is done.
        stride = 1 if retired and self.cfg.peer[0] == 'rr' else 2
        if self.had_reset and not direct:
            # Both tags can still hold old traffic. One request grant and
            # one reply grant suffice to free at least one of them.
            due = opening(req, issue, stride) + max(self.cfg.first, self.cfg.retry)
            issue = opening(ret, due, stride) + 1
        # At most one request ahead. By the time the retry is due, only
        # one other tag can precede it in oldest-due order.
        grants = 1 if direct else 2
        retry_due = opening(req, issue, grants*stride) + self.cfg.retry
        return opening(ret, retry_due, 2*stride) + 1

    def step(self, edge, reset, beat):
        if type(edge) != int or edge != self.edge or type(reset) != bool:
            raise ValueError('expected consecutive edges from zero and a Boolean reset')
        sample(beat)  # validate idle encoding and raw field ranges
        self.edge += 1
        if self.alarm is not None:
            return self.status
        index, data, last, fire = beat
        if reset:
            if self.position or self.origin is not None:
                if self.origin is None:
                    self.origin = edge
                self.deadline = self.limit(edge)
            self.had_reset = True
            self.position = 0
            self.held = None
        ready = int(self.cfg.ready[edge % len(self.cfg.ready)])
        broken_hold = self.held is not None and self.held != (index,data,last)
        if broken_hold or (index >= 0 and (reset or index != self.position
                                          or last != int(index == 3) or fire != ready)):
            self.status, self.alarm = 'protocol', edge
        elif index >= 0:
            # Visibility requires an offer, even if acceptance comes later.
            self.held = None if fire else (index,data,last)
            self.position = (self.position + fire) % 4
            self.origin = self.deadline = None
            self.status = 'clear'
        elif self.deadline is not None:
            self.status = 'pending'
            if edge >= self.deadline:
                self.status, self.alarm = 'timeout', edge
        return self.status


HEADER = 'edge,reset,index,data,last,fire'


def audit(cfg, lines):
    """One pass over a CSV prefix. Validate the suffix even after an alarm."""
    watch = Watch(cfg)
    source = iter(lines)
    if next(source, '').rstrip('\r\n') != HEADER:
        raise ValueError('bad sink header')
    for line in source:
        if len(line) > 80 or watch.edge >= 100000:
            raise ValueError('capture limit exceeded')
        fields = line.rstrip('\r\n').split(',')
        if len(fields) != 6:
            raise ValueError('expected six columns')
        t = integer(fields[0],0,99999)
        reset = bool(integer(fields[1],0,1))
        beat = [integer(fields[2],-1,3),integer(fields[3],0,255),
                integer(fields[4],0,1),integer(fields[5],0,1)]
        watch.step(t,reset,beat)
    if not watch.edge:
        raise ValueError('empty capture')
    return dict(status=watch.status, edges=watch.edge, origin=watch.origin,
                deadline=watch.deadline, alarm=watch.alarm)
