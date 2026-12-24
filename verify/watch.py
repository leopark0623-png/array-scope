"""Predict the complete tagged bus from the stimulus alone, including idle edges."""
from collections import deque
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
    mesh: bool = False
    shift: int = 0
    depth: int = 0
    width: int = 0
    oldest: bool = False
    timing: str = "direct"
    shape: tuple = ()
    skew: int | str = 0
    data: tuple = ()
    combined: bool = False
    alternate_tags: bool = False
    feedback: int = -1
    sink: tuple = ()  # pending capacity, service width, periodic enable
    bursts: tuple = ()

    def __post_init__(self):
        require(all(type(x) is int for x in (self.tags, self.delay, self.first, self.second,
                                                self.lifetime, self.bits, self.echo_delay,
                                                self.second_delay, self.stalls, self.resets,
                                                self.shift, self.depth, self.width))
                and type(self.oldest) is bool and (not self.oldest or self.depth>0)
                and (self.timing=="direct" or (self.oldest and self.timing in ("serial","overlap")))
                and type(self.shape) is tuple and (type(self.skew) is int or self.skew=="auto")
                and ((not self.shape and self.skew==0) or
                     (self.depth and len(self.shape)==3 and all(type(v) is int for v in self.shape)
                      and 1<=self.shape[0]<=6 and 2<=self.shape[1]<=32 and 1<=self.shape[2]<=6
                      and (self.skew=="auto" or 0<=self.skew<=3)))
                and -4<=self.shift<=4
                and ((self.depth==self.width==0) or (1<=self.depth<=4 and 1<=self.width<=4))
                and (not (self.depth or self.shift) or (self.mesh and self.pattern=='double'))
                and type(self.earliest) is bool and (not self.earliest or self.stalls>=0)
                and type(self.mesh) is bool and (not self.mesh or (self.extra and self.earliest))
                and type(self.extra) is int and 0<=self.extra<=15
                and (not self.extra or (self.bits==1 and self.stalls>=0 and not self.caps))
                and type(self.caps) is tuple and (not self.caps or
                     (len(self.caps)==2 and self.stalls>=0 and
                      all(type(n) is int and 0<=n<=4 for n in self.caps)))
                and self.sharing in ('','fill','greedy','credit','rolling','lend','rolling_buf','lend_buf') and (not self.sharing or self.earliest)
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

        require(type(self.combined) is bool and type(self.alternate_tags) is bool,
                'expected boolean admission options')
        require(not self.combined or self.sharing.endswith('_buf'), 'cap requires stage')
        require(type(self.sink) is tuple and (not self.sink or (
                self.feedback==1 and len(self.sink)==3 and
                all(type(n) is int for n in self.sink[:2]) and
                1<=self.sink[1]<=self.sink[0]<=self.depth and
                type(self.sink[2]) is str and len(self.sink[2])<=64 and
                '1' in self.sink[2] and not set(self.sink[2])-set('01'))), 'invalid credit sink')
        require(type(self.feedback) is int and self.feedback in (-1,0,1), 'invalid feedback')
        require((not self.alternate_tags and self.feedback<0) or (self.shape and self.depth and
                self.sharing in ('rolling','lend','rolling_buf','lend_buf')),
                'rotation and feedback require shaped rolling or lend')
        require(type(self.bursts) is tuple and len(self.bursts)<=256 and
                (not self.bursts or (self.sink and self.sink[1]>1 and
                 all(type(t) is int and 0<=t<65536 and self.sink[2][t%len(self.sink[2])]=='1'
                     for t in self.bursts) and tuple(sorted(set(self.bursts)))==self.bursts)),
                'invalid burst schedule')
        if self.sharing.endswith('_buf'):
            require(self.shape and self.depth, 'buffer requires a shaped memory link')
        require(type(self.data) is tuple,'expected generation tuple')
        if self.sharing in ('rolling','lend','rolling_buf','lend_buf'):
            # Check the tight back-to-back acceptance case with the
            # existing finite game and the two isolated release bounds.
            from .guarantee import game
            require(self.echo_delay+self.resets<=self.lifetime and
                    self.second_delay+self.resets<=self.lifetime and
                    game(1,self.lifetime,self.echo_delay,self.second_delay,
                         self.stalls,self.resets)[0], 'insufficient rolling replay lifetime')
        if self.data:
            require(self.shape and len(self.data)==3,'need three shaped generations')
            m,k,n = self.shape
            for block in self.data:
                require(type(block) is tuple and len(block)==k*(m+n)
                        and all(type(x) is int and -128<=x<=127 for x in block),
                        'invalid signed matrix pair')

    def line(self):
        suffix = '' if (self.policy,self.pattern) == ('cyclic','single') else f' {self.policy} {self.pattern}'
        if self.lifetime:
            suffix = f' {self.policy} {self.pattern} {self.lifetime} {self.bits} {self.echo_delay}'
        if self.second_delay:
            suffix += f' {self.second_delay}'
        if self.stalls>=0:
            policy = self.sharing or ('early' if self.earliest else 'bound')
            policy += ('_cap' if self.combined else '') + ('_rr' if self.alternate_tags else '')
            if self.feedback>=0:
                policy += f'_fb{self.feedback}'
            suffix += f' {policy} {self.stalls} {self.resets}'
        if self.extra:
            suffix += f' extra {self.extra}'
        if self.caps:
            suffix += f' cap {self.caps[0]} {self.caps[1]}'
        if self.mesh:
            suffix += ' mesh'
        if self.shift or self.depth:
            suffix += f' shift {self.shift}'
        if self.depth:
            order = 'oldest' if self.oldest else 'fifo'
            if self.timing!='direct':
                order = self.timing
            suffix += f' {order} {self.depth} {self.width}'
        if self.shape:
            suffix += ' shape '+' '.join(map(str,(*self.shape,self.skew)))
        if self.sink:
            suffix += ' sink '+' '.join(map(str,self.sink))
        if self.bursts:
            suffix += f' burst {len(self.bursts)} '+' '.join(map(str,self.bursts))
        if self.data:
            suffix += ' data '+' '.join(str(v) for block in self.data for v in block)
        return f'{self.tags} {self.delay} {self.mask} {self.first} {self.second}{suffix}\n'


def operands(g, i):
    return -128 + 37*i + g, 127 - 19*i - g


def workload(mesh,g,shape=(),skew=0,data=()):
    """Return (load clocks, packets, flush clocks, store clocks) per tile and flat C."""
    if not mesh:
        pairs = [operands(g,i) for i in range(4)]
        return [(2,[f'0 {a} 1 {b}' for a,b in pairs],0,1)], str(sum(a*b for a,b in pairs))

    m,k,n = shape or (3,8,3)
    if data:
        block = data[g]
        rows = [block[i*k:(i+1)*k] for i in range(m)]
        cols = [block[m*k+j::n] for j in range(n)]
    else:
        rows = [[(53*i+37*q+g)%256-128 for q in range(k)] for i in range(m)]
        cols = [[127-(61*j+19*q+g)%256 for q in range(k)] for j in range(n)]
    result = [sum(a*b for a,b in zip(row,col)) for row in rows for col in cols]
    tiles = []
    prev = (None,None)
    for band,i in enumerate(range(0,m,2)):
        order = list(range(0,n,2))
        for j in (reversed(order) if band%2 else order):
            left,right = rows[i:i+2],cols[j:j+2]
            loads = sum((len(panel)*k+3)//4 for panel,changed in
                        ((left,i!=prev[0]),(right,j!=prev[1])) if changed)
            prev = i,j
            # Build each wave from lane arrival times. Bucket by independent
            # bank port, then transpose the buckets into arbitration rounds.
            waves = [{} for _ in range(k-1+max(len(left),len(right)))]
            for side,panel in enumerate((left,right)):
                for lane,data in enumerate(panel):
                    for q,value in enumerate(data):
                        address = q*len(right)+lane if side else lane*k+q
                        word,bank = divmod(address,4)
                        if not side and skew=='auto':
                            # Adjacent blocks of this many words alternate phase.
                            stride = (k-1)//4
                            if (k-1)%4==0:
                                block = stride & -stride
                                bank += (word//block)%2
                        elif not side:
                            bank += skew*word
                        port = side,bank%4
                        waves[q+lane].setdefault(port,[]).append((2*side+lane,value))
            packets = []
            for wave in waves:
                for r in range(max(map(len,wave.values()))):
                    items = sorted(v[r] for v in wave.values() if r<len(v))
                    packets.append(' '.join(f'{lane} {value}' for lane,value in items))
            tiles.append((loads,packets,min(len(left),len(right))-1,len(left)*len(right)))
    return tiles,' '.join(map(str,result))


def predict(case, *, packed=False, slow_read=None):
    """Calendar for two interrupted jobs and one complete product.

    Requests keyed by issue edge survive resets. Only uncollected reads
    of the current job live in the FIFO. Positive latency and age tie
    breaking guarantee that a held winner cannot be overtaken.
    """
    # A copy is another calendar event. Key -1 wins due-time ties but
    # never consumes storage, enters the FIFO or starts another timer.
    require(not packed or case.depth, 'packed parity needs a finite link')
    require(slow_read is None or (case.shape and type(slow_read) is int and
                                  0 <= slow_read < 65536), 'bad logical read')
    pending = {}
    # All undelivered originals still own their address. Only the oldest
    # completed one may have left the serializer queue for the buffer.
    parked = None
    last_tag = 1
    uses = [0]*(2*case.tags)
    serial = {}
    released = {}
    copied = False
    sources = []
    pair = {}
    shared = Shared(case) if case.sharing in ('rolling','lend','rolling_buf','lend_buf') else None
    codes = [(1 << case.bits) + bool(case.extra & (1<<a)) for a in range(2*case.tags)]
    fifo = []     # (issue time, physical address), in program order
    bound = None
    special = {9:9, 10:9} if case.mesh else {3:3, 4:3}
    if case.pattern == 'double':
        window = 20+case.shift if case.mesh else 8
        special.update({window:window,window+1:window})
    # Only unfinished packets need the serializer. Completed packets
    # consume queue capacity until admission or direct delivery.
    service = deque()
    active = None
    booked = None
    gen = issued = start = tile = 0
    tiles,result = workload(case.mesh,gen,case.shape,case.skew,case.data)
    commit = None
    def charged_count():
        return len(pending) - int(parked is not None and not case.combined)

    limit,width,enable = case.sink or (1,1,'1')
    peaks = set(case.bursts)
    transit = 0
    for t in range(65536 if case.shape else 4096):
        opening = charged_count()
        quota = width if not peaks or t in peaks else 1
        arrived = min(quota,transit) if enable[t%len(enable)]=='1' else 0
        retained = transit-arrived
        # A privately staged response may have paid its credit already.
        can_offer = retained<limit or (parked is not None and not case.combined)
        # The register holds an unfinished request, not a new queue slot.
        first = booked is not None
        if first:
            require(active is None,'grant collides with in-flight bytes')
            active,booked = booked,None
        may_grant = active is None or (case.timing=='overlap' and active[2]<=case.width)
        if may_grant and service:
            if case.oldest:
                choice = min((x for x in service if x[1]<=t),default=None)
                if choice is not None:
                    service.remove(choice)
                    if case.timing=='direct':
                        active,first = choice,True
                    else:
                        booked = choice
                        key = booked[0]
                        tag,slot = divmod(pending[key][1],2)
                        yield f'grant {tag} {slot} {serial[key]}'
            elif service[0][1]<=t:
                active = service.popleft()
        if first:
            key = active[0]
            tag,slot = divmod(pending[key][1],2)
            yield f'select {tag} {slot} {serial[key]}'
        if active is not None:
            key,release,remaining = active
            n = min(remaining,case.width)
            yield f'beat {n} {len(pending)-int(parked is not None)}'
            if remaining>n:
                active = key,release,remaining-n
            else:
                active = None
                _,addr,data = pending[key]
                pending[key] = t,addr,data
        if t in (case.first, case.second):
            require(commit is None or t < commit, 'reset after publication')
            if shared and pair:
                shared.reset()
            gen += 1
            issued, start, commit, tile = 0, t+1, None, 0
            tiles,result = workload(case.mesh,gen,case.shape,case.skew,case.data)
            bound = None
            fifo.clear()
            if case.feedback>=0:
                yield f'balance {opening} {case.depth-opening-retained} {retained} {arrived}'
                transit = retained
            yield f'reset {t}'
            continue

        tail = commit is not None and t >= commit
        if tail and not pending and not pair and not transit:
            require(gen == 2, "reset after publication")
            yield f'end {commit} {result}'
            return

        ready = case.mask[t % len(case.mask)] == '1'
        handoff = None
        if case.sharing.endswith('_buf') and (case.combined or retained<limit):
            incoming = min((k for k in pending if k!=parked and pending[k][0]<=t),
                           key=lambda k:(pending[k][0],k), default=None)
            if incoming is not None:
                _,address,payload = pending[incoming]
                handoff = f'admit {address//2} {address%2} {serial[incoming]} {payload}'
        borrow = False
        turn = min(pair) if pair and min(pair)<=t else None
        if shared and pair:
            due = can_offer and any(p[0]<=t for p in pending.values())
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
            stamp,addr,data = pair[turn]
            tag,slot = divmod(addr,2)
            name = 'discard' if ready else 'hold-copy'
            yield f'{name} {tag} {slot} {serial[stamp]} {data}'
            if ready:
                del pair[turn]
        elif can_offer and pending and (not pair or borrow or (case.stalls<0 and ready)):
            key = min(pending, key=lambda i: (pending[i][0], i))
            due, addr, data = pending[key]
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
                yield f'{name} {tag} {slot} {serial[key]} {data}'
                if ready:
                    del pending[key]
                    if key != -1:
                        released[addr,serial[key]] = t
                        if case.second_delay:
                            if len(sources)<2:
                                sources.append((t,key,addr,data))
                                if case.sharing in ('rolling','lend','rolling_buf','lend_buf'):
                                    shared.arm(t)
                                    pair[len(sources)-1] = key,addr,data
                                elif len(sources)==2:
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
                            pending[-1] = t+case.echo_delay, addr, data
                            serial[-1] = serial[key]
                            copied, presented, deadline = True, False, t+case.lifetime

        # Link completion times are ordered. Receiver selection above
        # therefore needs no stage flag, only the oldest pending packet.
        if parked not in pending:
            parked = None
        if parked is None and handoff is not None:
            yield handoff
            if incoming in pending:
                parked = incoming
        loads,payloads,flush,stores = tiles[tile]
        if fifo and fifo[0][0] not in pending:
            head, addr = fifo.pop(0)
            tag, slot = divmod(addr,2)
            yield f'collect {tag} {slot} {serial[head]}'
            if issued == len(payloads) and not fifo:
                start = t+1+flush+stores
                if tile+1 == len(tiles):
                    commit = start+1
                else:
                    tile += 1
                    issued = 0
                    loads,payloads,_,_ = tiles[tile]

        cap = case.caps[gen] if gen<len(case.caps) else len(payloads)
        request = t >= start+loads and issued < cap
        if request and len(fifo) == 2 and case.lifetime:
            yield 'wait credit'
        # Infer releases from occupancy before granting this edge's request.
        charged = charged_count()
        returned_now = opening-charged
        if case.feedback==1:
            transit = retained+returned_now
            require(0<=transit<=limit, 'overflow in reference credit channel')
        else:
            arrived = returned_now
        if request and len(fifo)<2 and case.depth and charged+transit>=case.depth:
            yield 'wait queue'
            request = False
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
                if case.alternate_tags:
                    free = {a for a in free if a//2!=last_tag} or free
                addr = min(free)
                tag, slot = divmod(addr,2)
                last_tag = tag
                if case.policy == 'whole':
                    bound = tag
                if slow_read is None:
                    due = special[t]+case.delay if t in special else t+1
                else:
                    # Reconstruct the position from the matrix work plan.
                    ordinal = issued + sum(len(row[1]) for row in tiles[:tile])
                    delay = case.delay if ordinal == slow_read else 1
                    due = t + delay
                    yield f'latency {ordinal} {delay}'
                serial[t] = uses[addr] % codes[addr]
                uses[addr] += 1
                if case.depth:
                    lanes = len(payloads[issued].split())//2
                    # Each active byte contributes one parity bit. Round
                    # up at packet boundaries, with no inter-packet sharing.
                    size = (9*lanes+7)//8 if packed else lanes
                    service.append((t,due,size))
                    due = float('inf')
                pending[t] = due, addr, payloads[issued]
                fifo.append((t,addr))
                issued += 1
                yield f'issue {tag} {slot} {serial[t]}'
        if case.feedback>=0:
            used = charged_count()
            yield f'balance {used} {case.depth-used-transit} {transit} {arrived}'
        yield f'{"tail" if tail else "tick"} {t}'
    raise ValueError('bus failed to drain')


def check(case, lines, *, packed=False, slow_read=None):
    """Consume an iterator of lines for one job series. Fail at the first divergence."""
    t = 0
    for want, got in zip_longest(predict(case, packed=packed, slow_read=slow_read), lines):
        if want != got:
            raise ValueError(f'{case.line().strip()} clock {t}: expected {want}, observed {got}')
        if want.startswith(('tick ', 'reset ', 'tail ')):
            t += 1
    return t
