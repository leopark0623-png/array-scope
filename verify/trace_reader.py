"""Verify every trace-reader edge from an issue ledger and immutable input rows."""
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess

BINARY = Path(__file__).resolve().parents[1] / 'build' / 'trace-reader'
FIELDS = 'reset issue issue_tag reply reply_tag stale offer payload sent stored claimed overflow'.split()


RING_FIELDS = 'append written owner observed alias blocked'.split()


@dataclass(frozen=True)
class Case:
    records: tuple  # (first readable clock, (M,K,N,D), first latency, retry latency)
    depth: int = 2
    mode: str = 'reserve'
    ready: str = '1'
    resets: tuple = ()

    def encode(self):
        values = [self.depth,self.mode,self.ready,len(self.resets),*self.resets,len(self.records)]
        for edge,fields,delay,retry in self.records:
            values.extend((edge,*fields,delay,retry))
        return ' '.join(map(str,values))


@dataclass(frozen=True)
class RingCase(Case):
    capacity: int = 1
    policy: str = 'commit'

    def encode(self):
        return f'{self.capacity} {self.policy} {super().encode()}'


def pack(fields,last):
    m,k,n,d = fields
    return (((int(last)*256+d)*32+n)*8192+k)*32+m


def validate_service(service):
    if (type(service) is not tuple or len(service) != 2 or
            any(type(m) is not str or len(m)>32 or '1' not in m or set(m)-set('01')
                for m in service)):
        raise ValueError('invalid service masks')


def check(case, trace, *, allow_idle=False, reader_tags=2, recovery="eager", guard_until=None, allow_edge=None, sink_bits=None, keep_head=False, keep_slots=False, service=None, samples=None, windows=None):
    """Use sequence numbers and issue epochs instead of a physical slot array."""
    if not isinstance(trace,list):
        raise ValueError('expected a trace')
    if type(reader_tags) is not int or not 2<=reader_tags<=4:
        raise ValueError('expected 2 to 4 reader tags')
    if recovery not in ('eager','head','spare','cooldown'):
        raise ValueError('invalid recovery policy')
    if guard_until is not None and (type(guard_until) is not int
            or not 0<=guard_until<=100000 or recovery=='eager'):
        raise ValueError('invalid guard cutoff')
    if allow_edge is not None and (type(allow_edge) is not int or not 0<=allow_edge<100000
            or guard_until is not None or recovery=='eager'):
        raise ValueError('invalid single-edge release')
    if sink_bits is not None and (type(sink_bits) is not int or sink_bits not in (8,16,32)):
        raise ValueError('invalid sink width')
    if type(keep_head) is not bool or (keep_head and sink_bits is None):
        raise ValueError('invalid sink reset contract')
    if type(keep_slots) is not bool or (keep_slots and (not keep_head or case.depth != 2
            or case.mode != 'reserve' or not isinstance(case, RingCase) or case.policy != 'commit')):
        raise ValueError('invalid slot retention')
    per_word = 32 // (sink_bits or 32)
    req = ret = '1'
    if service is not None:
        validate_service(service)
        req, ret = service
        if not isinstance(samples, list) or len(samples) != len(trace):
            raise ValueError('invalid service trace')
    elif samples is not None:
        raise ValueError('unexpected service trace')
    if windows is not None:
        req, ret = windows
        if service is None or len(req)!=len(trace) or len(ret)!=len(trace):
            raise ValueError('invalid arbitration windows')
    # Reserve the next unused service date at issue. Unlike the C++ port,
    # this reference never scans tag ages to select the FIFO head.
    bookings = {}
    cursor = 0
    transfers = 0
    waits = 0
    ids = set(range(reader_tags))
    count = len(case.records)
    inflight = {}  # physical tag -> due, issue epoch, sequence
    epoch = sent = 0
    cancelled_at = {}
    attempted = set()
    issued = set()
    complete = {}  # requested sequence -> actual source sequence
    ring = isinstance(case,RingCase)
    columns = FIELDS + RING_FIELDS if ring else FIELDS
    written = 0
    for t,row in enumerate(trace):
        if sent == count and not inflight and not allow_idle:
            raise ValueError('extra clock')
        if not isinstance(row,list) or len(row)!=len(columns) or any(type(x)!=int for x in row):
            raise ValueError(f'clock {t} invalid sample')
        free = sorted(ids-inflight.keys())
        reset = t in case.resets
        if reset:
            cancelled_at[epoch] = t
            epoch += 1
            if keep_head:
                if not keep_slots:
                    complete = {sent: complete[sent]} if sent in complete else {}
                issued = set(complete)
            else:
                transfers = 0
                complete.clear()
                issued.clear()
        offer = sent if sent in complete else -1
        value = 0
        if offer>=0:
            record = complete[sent]
            value = pack(case.records[record][1],record==count-1)
        if offer>=0 and case.ready[t%len(case.ready)]=='1':
            # Count accepted beats since the last sink reset.
            transfers += 1
            if transfers % per_word == 0:
                issued.remove(sent)
                del complete[sent]
                sent += 1

        due = [(d,tag) for tag,(d,_,_) in inflight.items() if d<=t]
        reply = tag = -1
        stale = overflow = False
        physical,observed,alias = -1,0,False
        if due and ret[t % len(ret)] == '1':
            _,tag = min(due)
            _,owner,reply = inflight.pop(tag)
            stale = owner!=epoch
            # Last append in this residue class strictly before this edge.
            physical = written-1-(written-1-reply)%case.capacity if ring else reply
            observed = pack(case.records[physical][1],physical==count-1)
            alias = not stale and physical!=reply
            if alias and case.policy!='early':
                raise ValueError(f'clock {t} unsafe reuse')
            if not stale:
                overflow = len(complete)==case.depth
                if not overflow:
                    complete[reply] = physical

        # Find the first missing sequence from the ledger, independent
        # of the number of occupied response slots.
        first = sent
        while first in issued:
            first += 1
        append,blocked = -1,0
        if ring and written<count and case.records[written][0]<=t:
            victim = written-case.capacity
            if victim >= (first if case.policy=='early' else sent):
                blocked = 1
            elif case.policy=='pin' and any(seq==victim for _,_,seq in inflight.values()):
                blocked = 2
            else:
                append = written
                written += 1
        room = len(complete if case.mode=='blind' else issued)<case.depth
        launch = port = -1
        if (not reset and not overflow and free and room and
                (case.mode!='serial' or len(free)==reader_tags) and first<count):
            release,_,latency,retry = case.records[first]
            available = first<written if ring else release<=t
            # Count older epochs in the issue ledger after retirement.
            draining = any(owner<epoch for _,owner,_ in inflight.values())
            unrestricted = t == allow_edge or (guard_until is not None and t>=guard_until)
            policy = 'eager' if unrestricted else recovery
            if policy == 'cooldown':
                # First reset after launch, regardless of later resets.
                draining = any(owner < epoch and t - cancelled_at[owner] <= 7
                               for _, owner, _ in inflight.values())
            keep = int(policy in ('spare', 'cooldown'))
            if available and first != sent and draining and (policy=='head' or len(free)<=keep):
                waits += 1
            elif available:
                launch,port = first,free[0]
                grant = max(t, cursor)
                if windows is None:
                    grant += (req*2).index('1', grant % len(req)) - grant % len(req)
                else:
                    grant = req.index('1', grant)
                bookings[grant] = (port, first)
                cursor = grant+1
                inflight[port] = (grant+(retry if first in attempted else latency),epoch,first)
                attempted.add(first)
                issued.add(first)
        if service is not None:
            head = bookings[min(bookings)] if bookings else (-1, -1)
            sample = [*head, int(t in bookings), len(bookings), len(due)]
            actual = samples[t]
            if actual != sample or any(type(v) is not int for v in actual):
                raise ValueError(f'clock {t} expected service {sample} got {actual}')
        bookings.pop(t, None)
        expected = [int(reset),launch,port,reply,tag,int(stale),offer,value,sent,
                    len(complete),len(issued),int(overflow)]
        if ring:
            expected.extend([append,written,physical,observed,int(alias),blocked])
        for key,actual,want in zip(columns,row,expected,strict=True):
            if actual!=want:
                raise ValueError(f'clock {t} {key} expected {want} got {actual}')
        if overflow:
            if case.mode!='blind' or t+1!=len(trace):
                raise ValueError('unexpected overflow')
            return
        if case.mode!='blind' and len(issued)>case.depth:
            raise ValueError('overcommitted storage')
    if sent!=count or inflight:
        raise ValueError('unfinished stream or outstanding return')
    if recovery!='eager':
        return waits


def batch(cases, binary=BINARY):
    cases = list(cases)
    ring = [isinstance(c,RingCase) for c in cases]
    if any(ring) and not all(ring):
        raise ValueError('mixed reader formats')
    command = [binary,'--ring'] if any(ring) else [binary]
    lines = ''.join(case.encode()+'\n' for case in cases)
    out = subprocess.run(command,input=lines,text=True,capture_output=True,check=True)
    for case,line in zip(cases,out.stdout.splitlines(),strict=True):
        trace = json.loads(line)
        check(case,trace)
        yield trace


def delivery(trace):
    return next((i+1 for i,row in enumerate(trace) if row[7]>=2**31 and row[8]>row[6]),None)
