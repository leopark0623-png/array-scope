"""Schedule responses from prefix dots without simulating a backing store."""
from bisect import bisect_left
from heapq import heappush, heappop, heapify
from dataclasses import dataclass


@dataclass(frozen=True)
class JobDelays:
    """Write then read, one row per reset generation including generation zero."""
    rows: tuple

    def __post_init__(self):
        if (not isinstance(self.rows, tuple) or not 1 <= len(self.rows) <= 16
                or any(not isinstance(row,tuple) or len(row)!=2
                       or any(type(d) is not int or not 1<=d<=64 for d in row)
                       for row in self.rows)):
            raise ValueError('expected 1..16 pairs of delays in 1..64')

    def encode(self):
        return 'jobs:' + ','.join(str(d) for row in self.rows for d in row)


@dataclass(frozen=True)
class LogicalDelays:
    """Periodic potential spill operations in one execution attempt."""
    values: tuple

    def __post_init__(self):
        if (not isinstance(self.values, tuple) or not 1 <= len(self.values) <= 32
                or any(type(d) is not int or not 1 <= d <= 64 for d in self.values)):
            raise ValueError('expected 1..32 logical delays in 1..64')

    def encode(self):
        return 'logical:' + ','.join(map(str,self.values))


def spill_delay(delays, serial, generation, op, rank=None):
    if isinstance(delays, LogicalDelays):
        if type(rank) is not int or rank < 0:
            raise ValueError('missing logical spill rank')
        return delays.values[rank % len(delays.values)]
    if isinstance(delays, JobDelays):
        if not 0 <= generation < len(delays.rows) or op not in ('W','R'):
            raise ValueError('missing job or invalid operation')
        return delays.rows[generation][op=='R']
    return delays[serial % len(delays)]


class Calendar:
    def __init__(self, config, reset, trace, arbitration=None, enabled=None, credits=None):
        self.credits = credits
        self.arrival_order = []
        self.last_arrival = -1
        self.passed = set()
        self.enabled = enabled
        self.policy, self.slots, self.latencies, mask = config
        self.phase = [(mask+mask).index('1', i)-i for i in range(len(mask))]
        self.edges = reset
        self.blocked = frozenset(reset)
        self.trace = trace
        self.lane = 0
        self.due = []
        self.stores = {}
        self.completed = set()
        self.count = self.stale = self.peak = 0
        self.receipts = []
        self.used_writes = set()
        self.saved = None
        # Insertion order is retirement order. Resets may occur while the
        # response calendar advances in a single call.
        self.clean = {}
        self.arbitration = arbitration
        self.decisions = []
        self.contests = 0
        self.last_turn = (-1, 0)
        self.offer = (-1, None)

    def cancelled(self, issued, now):
        # Compare unbounded generation counts, independently of the DUT's
        # per-entry sticky invalidation bit. Neither endpoint is a reset.
        return bisect_left(self.edges,issued) != bisect_left(self.edges,now)

    def reserve(self, now, panel):
        """Book panel edges in the spill calendar. Only consecutive offers
        within a queue window need tracking, as its first panel is never due
        on entry. A gap or reset therefore breaks the offer chain.
        """
        self.before(now)
        spill = self.due[0][2] if self.due and self.due[0][0]<=now else -1
        if panel<0 and spill<0:
            return 0
        previous, owner = self.offer
        if previous != now-1 or owner is None:
            if min(panel,spill)<0:
                owner = int(panel>=0)
            elif self.arbitration in ('rr', 'rr-all'):
                last, winner = self.last_turn
                owner = 1 if self.cancelled(last,now) else 1-winner
            else:
                owner = int(self.arbitration=='panel')
        ready = int(self.phase[now % len(self.phase)]==0)
        if self.trace:
            self.decisions.append([now,panel,spill,owner,ready])
        self.offer = (now,None if ready else owner)
        if ready and min(panel,spill)>=0:
            self.contests += 1
        if ready and (min(panel,spill)>=0 or self.arbitration=='rr-all'):
            self.last_turn = (now,owner)
        if ready and owner:
            self.lane = now+1
            return 1
        return 0

    def retire(self, t):
        if not self.credits or self.credits[1]!='bounded':
            return heappop(self.due)
        # Rebuild the serialized link through the current grant. Requests
        # issued later have positive delay and cannot change this prefix.
        now = self.enabled[t] if self.enabled is not None else t
        for row in sorted(self.due):
            if row in self.arrival_order:
                continue
            wall = max(self.last_arrival+1,row[1])
            if wall>now:
                break
            self.last_arrival = wall
            self.arrival_order.append(row)
        index = 0
        for i,r in enumerate(self.arrival_order):
            if r[4]=='R':
                if not self.cancelled(r[3],t) and all(
                        w[2] not in self.passed and w[5]!=r[5] for w in self.arrival_order[:i]):
                    index = i
                    self.passed.update(w[2] for w in self.arrival_order[:i])
                break
        winner = self.arrival_order.pop(index)
        self.due.remove(winner)
        heapify(self.due)
        self.passed.discard(winner[2])
        return winner

    def trim(self, edge, capacity, allocation=False):
        expired = [p for p,t in self.clean.items() if self.cancelled(t,edge)]
        for p in expired:
            del self.clean[p]
        while len(self.clean)>capacity:
            if allocation and self.policy=='recent':
                del self.clean[next(iter(self.clean))]
            else:
                self.clean.popitem()

    def before(self, end):
        """Allocate the next available return edge strictly before end."""
        while self.due:
            t = max(self.lane, self.due[0][0])
            t += self.phase[t % len(self.phase)]
            while t in self.blocked:
                t += 1
                t += self.phase[t % len(self.phase)]
            if t >= end:
                break
            _, _, tag, issued, op, pos, x, y, width = self.retire(t)
            self.lane = t+1
            if self.arbitration=='rr-all':
                self.last_turn = (t,0)
            old = self.cancelled(issued,t)
            self.stale += old
            if self.trace:
                self.receipts.append([t, tag, op, pos, int(old), x, y])
            if op == 'W':
                del self.stores[pos]
                empty = not self.saved or self.cancelled(self.saved[1],t)
                admit = self.policy == 'retain' or (self.policy in ('first','unused') and empty)
                if self.policy in ('wide','guarded'):
                    # Inspect the live calendar after retirement and before issue.
                    blocked = self.policy == 'guarded' and any(
                        r[4]=='R' and not self.cancelled(r[3],t) for r in self.due)
                    admit = empty or (width > self.saved[2] and not blocked)
                if self.policy in ('spare','recent') and not old and issued not in self.used_writes:
                    self.clean[pos] = t
                    self.trim(t,min(2,self.slots-len(self.due)))
                if admit and not old and issued not in self.used_writes:
                    self.saved = (pos,t,width)
                self.used_writes.discard(issued)
            self.completed.add(tag)

    def source(self, pos, now):
        if self.policy in ('forward','retain','first','unused','wide','guarded','spare','recent'):
            if pos in self.stores and not self.cancelled(self.stores[pos],now):
                return 'Y'
            if pos in self.clean and not self.cancelled(self.clean[pos],now):
                return 'K'
            if self.saved and self.saved[0] == pos and not self.cancelled(self.saved[1],now):
                return 'K'
        return None

    def consume(self, source, pos):
        if source == 'K' and self.policy in ('first','unused','wide','guarded'):
            self.saved = None
        if source == 'K' and self.policy in ('spare','recent'):
            del self.clean[pos]
        if source == 'Y' and self.policy in ('unused','wide','guarded','spare','recent'):
            self.used_writes.add(self.stores[pos])

    def reason(self, op, pos, now):
        self.before(now)
        if len(self.due) >= self.slots:
            return 1
        if self.credits:
            depth,policy = self.credits
            # A full credit ledger can release one entry on the current
            # grant. Keep the pre-edge address and physical slot fences.
            if policy in ('split','bounded'):
                if op=='R' and sum(r[4]=='R' for r in self.due)>=depth:
                    return 4
            elif len(self.due)>=depth:
                first = max(self.lane,self.due[0][0],now)
                grant = first+self.phase[first % len(self.phase)]
                if policy=='strict' or grant>now or now in self.blocked:
                    return 4
        if self.policy == 'global':
            conflict = self.stores and (op == 'R' or self.cancelled(min(self.stores.values()),now))
            return 3 if conflict else 0
        return 2 if pos in self.stores else 0

    def grant(self, t, op, pos, x, y, rank=None, width=8):
        self.before(t+1)
        tag = self.count
        self.count += 1
        delay = spill_delay(self.latencies,tag,bisect_left(self.edges,t),op,rank)
        # Multiple physical due times can map to one local edge. Retain
        # physical ordering before breaking true ties by request ID.
        wall = t+delay if self.enabled is None else self.enabled[t]+delay
        due = wall if self.enabled is None else bisect_left(self.enabled,wall)
        heappush(self.due, (due, wall, tag, t, op, pos, x, y, width))
        if op == 'W':
            self.stores[pos] = t
        if len(self.due) == self.slots or (op == 'W' and self.saved and self.saved[0] == pos):
            self.saved = None
        if self.policy in ('spare','recent'):
            if op=='W':
                self.clean.pop(pos,None)
            self.trim(t,min(2,self.slots-len(self.due)),allocation=True)
        self.peak = max(self.peak, len(self.due))
        return tag

    def report(self):
        if self.due or len(self.completed) != self.count:
            raise ValueError('incomplete response calendar')
        extra = {} if not self.arbitration else dict(lane=self.decisions,contests=self.contests)
        return dict(**extra, returns=self.receipts, peak=self.peak, stale=self.stale,
                    completed=self.count)
