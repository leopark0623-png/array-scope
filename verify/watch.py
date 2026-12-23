"""Predict the complete tagged bus from the stimulus alone, including idle edges."""
from dataclasses import dataclass
from itertools import zip_longest
from .edges import require
from .pair import select
from .share import Shared
from .guarantee import bounded_turns


@dataclass(frozen=True)
class Case:
    tags: int
    delay: int
    mask: str
    first: int
    second: int
    policy: str = 'cyclic'
    pattern: str = 'single'
    lifetime: int = 0
    bits: int = 0
    echo_delay: int = 0
    second_delay: int = 0
    stalls: int = -1
    resets: int = 0
    earliest: bool = False
    sharing: str = ""
    extra: int = 0
    caps: tuple = ()

    def __post_init__(self):
        require(all(type(x) is int for x in (self.tags, self.delay, self.first, self.second,
                                                self.lifetime, self.bits, self.echo_delay,
                                                self.second_delay, self.stalls, self.resets))
                and type(self.earliest) is bool and (not self.earliest or self.stalls>=0)
                and type(self.extra) is int and 0<=self.extra<=15
                and (not self.extra or (self.bits==1 and self.stalls>=0 and not self.caps))
                and type(self.caps) is tuple and (not self.caps or
                     (len(self.caps)==2 and self.stalls>=0 and
                      all(type(n) is int and 0<=n<=4 for n in self.caps)))
                and self.sharing in ('','fill','greedy','credit') and (not self.sharing or self.earliest)
                and -1 <= self.stalls <= 64 and 0 <= self.resets <= 64
                and (self.resets==0 if self.stalls<0 else self.second_delay>0)
                and 0 <= self.second_delay <= self.lifetime
                and (not self.second_delay or (self.echo_delay and self.policy=='pool'))
                and 0 <= self.bits <= 3 and 0 <= self.echo_delay <= self.lifetime <= 64
                and ((self.tags == 2 and self.policy != 'whole') if self.lifetime
                     else self.bits == 0)
                and self.policy in ('cyclic','whole','pool')
                and (self.tags == 2 or self.policy == 'cyclic')
                and self.pattern in ('single','double')
                and 1 <= self.tags <= 4 and 2 <= self.delay <= 64
                and type(self.mask) is str and 1 <= len(self.mask) <= 64
                and not set(self.mask)-set('01') and '1' in self.mask
                and 0 <= self.first < self.second <= 63, 'invalid bus stimulus')

    def line(self):
        suffix = '' if (self.policy,self.pattern) == ('cyclic','single') else f' {self.policy} {self.pattern}'
        if self.lifetime:
            suffix = f' {self.policy} {self.pattern} {self.lifetime} {self.bits} {self.echo_delay}'
        if self.second_delay:
            suffix += f' {self.second_delay}'
        if self.stalls>=0:
            policy = self.sharing or ('early' if self.earliest else 'bound')
            suffix += f' {policy} {self.stalls} {self.resets}'
        if self.extra:
            suffix += f' extra {self.extra}'
        if self.caps:
            suffix += f' cap {self.caps[0]} {self.caps[1]}'
        return f'{self.tags} {self.delay} {self.mask} {self.first} {self.second}{suffix}\n'


def operands(g, i):
    return -128 + 37*i + g, 127 - 19*i - g


def predict(case):
    """One heap-free calendar for three dot products on one PE.

    Requests keyed by issue edge survive resets. Only uncollected reads
    of the current job live in the FIFO. Positive latency and age tie
    breaking guarantee that a held winner cannot be overtaken.
    """
    # A copy is another calendar event. Key -1 wins due-time ties but
    # never consumes storage, enters the FIFO or starts another timer.
    pending = {}
    uses = [0]*(2*case.tags)
    serial = {}
    released = {}
    copied = False
    sources = []
    pair = {}
    shared = None
    codes = [(1 << case.bits) + bool(case.extra & (1<<a)) for a in range(2*case.tags)]
    fifo = []     # (issue time, physical address), in program order
    bound = None
    special = {3:3, 4:3}
    if case.pattern == 'double':
        special.update({8:8, 9:8})
    gen = issued = start = 0
    commit = None
    for t in range(4096):
        if t in (case.first, case.second):
            require(commit is None or t < commit, 'reset after publication')
            if shared and pair:
                shared.reset()
            gen += 1
            issued, start, commit = 0, t+1, None
            bound = None
            fifo.clear()
            yield f'reset {t}'
            continue

        tail = commit is not None and t >= commit
        if tail and not pending and not pair:
            require(gen == 2, "reset after publication")
            result = sum(a*b for a,b in (operands(gen,i) for i in range(4)))
            yield f'end {commit} {result}'
            return

        ready = case.mask[t % len(case.mask)] == '1'
        borrow = False
        turn = min(pair) if pair and min(pair)<=t else None
        if shared and pair:
            due = any(p[0]<=t for p in pending.values())
            if due and case.sharing=='credit':
                winner = min(pending,key=lambda i:(pending[i][0],i))
                occupied = {a for _,a in fifo} | {a for _,a,_ in pending.values()}
                spare = any(a not in occupied and
                            t-released.get((a,uses[a]%codes[a]),-case.lifetime)>=case.lifetime
                            for a in range(len(codes)))
                due = spare and (winner,pending[winner][1]) in fifo
            choice = shared.choose(t,due)
            shared.observe(choice,ready)
            borrow = choice=='original'
            turn = None if borrow else choice
        if turn is not None:
            stamp,addr,(a,b) = pair[turn]
            tag,slot = divmod(addr,2)
            name = 'discard' if ready else 'hold-copy'
            yield f'{name} {tag} {slot} {serial[stamp]} 0 {a} 1 {b}'
            if ready:
                del pair[turn]
        elif pending and (not pair or borrow or (case.stalls<0 and ready)):
            key = min(pending, key=lambda i: (pending[i][0], i))
            due, addr, (a,b) = pending[key]
            tag, slot = divmod(addr,2)
            if due <= t:
                if key == -1:
                    # First possible service may move past the requested
                    # time because of a reset or an earlier outstanding read.
                    if not presented:
                        require(t <= deadline,'echo first offer exceeds lifetime')
                        presented = True
                    name = 'discard' if ready else 'hold-copy'
                else:
                    live = (key,addr) in fifo
                    name = ('hold','take')[ready] if live else ('old','drop')[ready]
                yield f'{name} {tag} {slot} {serial[key]} 0 {a} 1 {b}'
                if ready:
                    del pending[key]
                    if key != -1:
                        released[addr,serial[key]] = t
                        if case.second_delay:
                            if len(sources)<2:
                                sources.append((t,key,addr,(a,b)))
                                if len(sources)==2:
                                    if case.sharing:
                                        shared = Shared(case,sources[0][0],t)
                                        turns = (0,1) if shared.order else None
                                    else:
                                        solver = select if case.stalls<0 else bounded_turns
                                        turns = solver(case,sources[0][0],t)
                                    if turns is None:
                                        yield 'impossible' if case.stalls<0 else 'unproven'
                                        return
                                    pair = dict(zip(turns,(s[1:] for s in sources)))
                        elif case.echo_delay and not copied:
                            pending[-1] = t+case.echo_delay, addr, (a,b)
                            serial[-1] = serial[key]
                            copied, presented, deadline = True, False, t+case.lifetime

        if fifo and fifo[0][0] not in pending:
            head, addr = fifo.pop(0)
            tag, slot = divmod(addr,2)
            yield f'collect {tag} {slot} {serial[head]}'
            if issued == 4 and not fifo:
                commit = t+3  # final MAC, store and publication

        cap = case.caps[gen] if gen<len(case.caps) else 4
        request = t >= start+2 and issued < cap
        if request and len(fifo) == 2 and case.lifetime:
            yield 'wait credit'
        if request and len(fifo) < 2:
            # Subtract both in-flight packets and completed but uncollected
            # data from the physical address space before choosing a grant.
            live = {addr for _,addr in fifo}
            flight = {addr for k,(_,addr,_) in pending.items() if k != -1}
            free = set(range(2*case.tags)) - live - flight
            if case.policy != 'pool':
                stale = {addr//2 for addr in flight-live}
                owner = gen % case.tags if case.policy == 'cyclic' else bound
                free = {a for a in free if a//2 not in stale and
                        (owner is None or a//2 == owner)}
            physical = free
            free = {a for a in physical if
                    t - released.get((a,uses[a] % codes[a]),-case.lifetime) >= case.lifetime}
            if not free and case.lifetime:
                yield 'wait reuse' if physical else 'wait address'
            if free:
                addr = min(free)
                tag, slot = divmod(addr,2)
                if case.policy == 'whole':
                    bound = tag
                due = special[t]+case.delay if t in special else t+1
                serial[t] = uses[addr] % codes[addr]
                uses[addr] += 1
                pending[t] = due, addr, operands(gen,issued)
                fifo.append((t,addr))
                issued += 1
                yield f'issue {tag} {slot} {serial[t]}'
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
