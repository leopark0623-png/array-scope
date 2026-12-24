"""Schedule responses from prefix dots without simulating a backing store."""
from heapq import heappush, heappop


class Calendar:
    def __init__(self, config, reset, trace):
        self.policy, self.slots, self.latencies, mask = config
        self.phase = [(mask+mask).index('1', i)-i for i in range(len(mask))]
        self.reset = reset
        self.trace = trace
        self.lane = 0
        self.due = []
        self.stores = {}
        self.completed = set()
        self.count = self.stale = self.peak = 0
        self.receipts = []
        self.saved = None

    def before(self, end):
        """Allocate the next available return edge strictly before end."""
        while self.due:
            t = max(self.lane, self.due[0][0])
            t += self.phase[t % len(self.phase)]
            if t == self.reset:
                t += 1
                t += self.phase[t % len(self.phase)]
            if t >= end:
                break
            _, tag, issued, op, pos, x, y = heappop(self.due)
            self.lane = t+1
            old = issued < self.reset < t
            self.stale += old
            if self.trace:
                self.receipts.append([t, tag, op, pos, int(old), x, y])
            if op == 'W':
                del self.stores[pos]
                if self.policy == 'retain' and not old:
                    self.saved = (pos,t)
            self.completed.add(tag)

    def source(self, pos, now):
        if self.policy in ('forward','retain'):
            if pos in self.stores and not self.stores[pos] < self.reset < now:
                return 'Y'
            if self.saved and self.saved[0] == pos and not self.saved[1] < self.reset < now:
                return 'K'
        return None

    def reason(self, op, pos, now):
        self.before(now)
        if len(self.due) >= self.slots:
            return 1
        if self.policy == 'global':
            conflict = self.stores and (op == 'R' or min(self.stores.values()) < self.reset < now)
            return 3 if conflict else 0
        return 2 if pos in self.stores else 0

    def grant(self, t, op, pos, x, y):
        self.before(t+1)
        tag = self.count
        self.count += 1
        due = t + self.latencies[tag % len(self.latencies)]
        heappush(self.due, (due, tag, t, op, pos, x, y))
        if op == 'W':
            self.stores[pos] = t
        if len(self.due) == self.slots or (op == 'W' and self.saved and self.saved[0] == pos):
            self.saved = None
        self.peak = max(self.peak, len(self.due))
        return tag

    def report(self):
        if self.due or len(self.completed) != self.count:
            raise ValueError('incomplete response calendar')
        return dict(returns=self.receipts, peak=self.peak, stale=self.stale,
                    completed=self.count)
