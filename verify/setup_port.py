"""Independent descriptor-port reference using request records and service order."""
from heapq import heappop, heappush

from verify.tagged import Bookings, Request


def service_cost(config, tags, forecast=None):
    if not tags or forecast is not None or len(config) != 2:
        raise ValueError('expected tagged setup with a policy and service mask')
    policy, mask = config
    if (policy not in ('rr', 'fixed-r', 'fixed-p') or not isinstance(mask, str)
            or len(mask) > 32 or '1' not in mask or set(mask)-set('01')):
        raise ValueError('invalid shared setup policy or mask')
    from verify.restart_bound import gap
    return gap(mask) * (1 if policy == 'rr' else 2)


def validate_port(config, tags, replace, defer, forecast):
    service_cost(config, tags, forecast)
    if not replace or replace[0] != 'drain' or defer:
        raise ValueError('shared setup requires drain and eager or feedback issue')


class SharedBookings(Bookings):
    """Keep outstanding requests in due order. The last service times
    determine the oldest direction, even across generation changes.
    """
    def __init__(self, tags, config, feedback):
        super().__init__(tags, feedback=feedback)
        self.policy, self.mask = config
        self.last = {'requests': -2, 'replies': -1}
        self.fixed = ('requests', 'replies') if self.policy == 'fixed-r' else ('replies', 'requests')
        self.stats = dict.fromkeys(('closed', 'idle', 'missed', 'requests', 'replies', 'contests'), 0)

    def select(self, t, contenders):
        if self.mask[t % len(self.mask)] == '0':
            return 'closed'
        self.stats['contests'] += len(contenders) == 2
        if self.policy == 'rr':
            return min(contenders, key=self.last.get, default='idle')
        chosen, other = self.fixed
        self.fixed = other, chosen
        if chosen in contenders:
            return chosen
        return 'missed' if contenders else 'idle'

    def plan(self, start, pulse, owner, fields, read, port, events, trace):
        if port.due:
            raise ValueError('undrained spill before shared setup')
        t = release = start
        offsets = [8, 0]
        reserved = None
        while t < pulse and (offsets or self.old):
            if offsets and reserved is None and t >= release:
                used = {q.tag for q in self.old}
                reserved = min(set(range(self.capacity))-used, default=None)
            ready = self.old[0] if self.old and self.old[0].due <= t else None
            demands = []
            if ready:
                demands.append('replies')
            if reserved is not None:
                demands.append('requests')
            action = self.select(t, demands)
            self.stats[action] += 1
            if action in self.last:
                self.last[action] = t
            else:
                self.waits += 1
            if trace:
                req = ([-1, -1, 0] if reserved is None else
                       [offsets[-1], reserved, int(action == 'requests')])
                resp = ([-1, 0, -1, -1, 0, 0] if not ready else
                        [ready.tag, int(action == 'replies'), ready.owner,
                         ready.offset, ready.x, ready.y])
                events.append(['G', owner, *req, *resp])
            if action == 'replies':
                self.dropped += heappop(self.old).owner != owner
                release = t+1
            elif action == 'requests':
                pos = offsets.pop()
                j = pos//4
                due = t+self.delays[pos//8]
                heappush(self.old, Request(due, t, reserved, owner, pos, *fields[j:j+2]))
                self.peak = max(self.peak, len(self.old))
                self.count += 1
                if self.feedback and pos == 0:
                    release = t+self.feedback
                reserved = None
            t += 1
        return t
