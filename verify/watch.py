"""Predict the complete tagged bus from the stimulus alone, including idle edges."""
from dataclasses import dataclass
from itertools import zip_longest
from .edges import require


@dataclass(frozen=True)
class Case:
    tags: int
    delay: int
    mask: str
    first: int
    second: int
    policy: str = 'cyclic'
    pattern: str = 'single'

    def __post_init__(self):
        require(all(type(x) is int for x in (self.tags, self.delay, self.first, self.second))
                and self.policy in ('cyclic','whole','pool')
                and (self.tags == 2 or self.policy == 'cyclic')
                and self.pattern in ('single','double')
                and 1 <= self.tags <= 4 and 2 <= self.delay <= 64
                and type(self.mask) is str and 1 <= len(self.mask) <= 64
                and not set(self.mask)-set('01') and '1' in self.mask
                and 0 <= self.first < self.second <= 63, 'invalid bus stimulus')

    def line(self):
        suffix = '' if (self.policy,self.pattern) == ('cyclic','single') else f' {self.policy} {self.pattern}'
        return f'{self.tags} {self.delay} {self.mask} {self.first} {self.second}{suffix}\n'


def operands(g, i):
    return -128 + 37*i + g, 127 - 19*i - g


def predict(case):
    """One heap-free calendar for three dot products on one PE.

    Requests keyed by issue edge survive resets. Only uncollected reads
    of the current job live in the FIFO. Positive latency and age tie
    breaking guarantee that a held winner cannot be overtaken.
    """
    pending = {}  # issued -> due, physical address, operand pair
    fifo = []     # (issue time, physical address), in program order
    bound = None
    special = {3:3, 4:3}
    if case.pattern == 'double':
        special.update({8:8, 9:8})
    gen = issued = start = 0
    commit = None
    for t in range(2048):
        if t in (case.first, case.second):
            require(commit is None or t < commit, 'reset after publication')
            gen += 1
            issued, start, commit = 0, t+1, None
            bound = None
            fifo.clear()
            yield f'reset {t}'
            continue

        tail = commit is not None and t >= commit
        if tail and not pending:
            require(gen == 2, "reset after publication")
            result = sum(a*b for a,b in (operands(gen,i) for i in range(4)))
            yield f'end {commit} {result}'
            return

        if pending:
            key = min(pending, key=lambda i: (pending[i][0], i))
            due, addr, (a,b) = pending[key]
            tag, slot = divmod(addr,2)
            if due <= t:
                live = (key,addr) in fifo
                ready = case.mask[t % len(case.mask)] == '1'
                name = ('hold','take')[ready] if live else ('old','drop')[ready]
                yield f'{name} {tag} {slot} 0 0 {a} 1 {b}'
                if ready:
                    del pending[key]

        if fifo and fifo[0][0] not in pending:
            _, addr = fifo.pop(0)
            tag, slot = divmod(addr,2)
            yield f'collect {tag} {slot} 0'
            if issued == 4 and not fifo:
                commit = t+3  # final MAC, store and publication

        if t >= start+2 and issued < 4 and len(fifo) < 2:
            # Subtract both in-flight packets and completed but uncollected
            # data from the physical address space before choosing a grant.
            live = {addr for _,addr in fifo}
            flight = {addr for _,addr,_ in pending.values()}
            free = set(range(2*case.tags)) - live - flight
            if case.policy != 'pool':
                stale = {addr//2 for addr in flight-live}
                owner = gen % case.tags if case.policy == 'cyclic' else bound
                free = {a for a in free if a//2 not in stale and
                        (owner is None or a//2 == owner)}
            if free:
                addr = min(free)
                tag, slot = divmod(addr,2)
                if case.policy == 'whole':
                    bound = tag
                due = special[t]+case.delay if t in special else t+1
                pending[t] = due, addr, operands(gen,issued)
                fifo.append((t,addr))
                issued += 1
                yield f'issue {tag} {slot} 0'
        yield f'{"tail" if tail else "tick"} {t}'
    raise ValueError('bus failed to drain')


def check(case, lines):
    """Consume an iterator of lines for one job series. Fail at the first divergence."""
    t = 0
    for want, got in zip_longest(predict(case), lines):
        if want != got:
            raise ValueError(f'{case.line().strip()} clock {t}: expected {want}, observed {got}')
        if want.startswith(('tick ', 'reset ', 'tail ')):
            t += 1
    return t
