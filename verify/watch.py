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

    def __post_init__(self):
        require(all(type(x) is int for x in (self.tags, self.delay, self.first, self.second))
                and 1 <= self.tags <= 4 and 2 <= self.delay <= 64
                and type(self.mask) is str and 1 <= len(self.mask) <= 64
                and not set(self.mask)-set('01') and '1' in self.mask
                and 0 <= self.first < self.second <= 63, 'invalid bus stimulus')

    def line(self):
        return f'{self.tags} {self.delay} {self.mask} {self.first} {self.second}\n'


def operands(g, i):
    return -128 + 37*i + g, 127 - 19*i - g


def predict(case):
    """One heap-free calendar for three dot products on one PE.

    Requests keyed by issue edge survive resets. Only uncollected reads
    of the current job live in the FIFO. Positive latency and age tie
    breaking guarantee that a held winner cannot be overtaken.
    """
    pending = {}  # issued -> due, tag, slot, operand pair
    fifo = []     # (issue time, slot), in program order
    gen = issued = start = 0
    commit = None
    for t in range(2048):
        if t in (case.first, case.second):
            require(commit is None or t < commit, 'reset after publication')
            gen += 1
            issued, start, commit = 0, t+1, None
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
            due, tag, slot, (a,b) = pending[key]
            if due <= t:
                live = (key,slot) in fifo
                ready = case.mask[t % len(case.mask)] == '1'
                name = ('hold','take')[ready] if live else ('old','drop')[ready]
                yield f'{name} {tag} {slot} 0 0 {a} 1 {b}'
                if ready:
                    del pending[key]

        tag = gen % case.tags
        if fifo and fifo[0][0] not in pending:
            _, slot = fifo.pop(0)
            yield f'collect {tag} {slot} 0'
            if issued == 4 and not fifo:
                commit = t+3  # final MAC, store and publication

        # A wrapped tag is blocked until its last stale reply transfers.
        alias = any(p[1] == tag and (i,p[2]) not in fifo for i,p in pending.items())
        if t >= start+2 and issued < 4 and len(fifo) < 2 and not alias:
            slot = int(bool(fifo) and fifo[0][1] == 0)
            due = 3+case.delay if t in (3,4) else t+1
            pending[t] = due, tag, slot, operands(gen,issued)
            fifo.append((t,slot))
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
