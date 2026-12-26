"""AS2 producer reference. Only predicted replies feed back into issue decisions."""
from dataclasses import dataclass

from verify.split_k import expected
from verify.trace_reader import validate_service


@dataclass(frozen=True)
class Plan:
    cycles: int
    installs: tuple
    words: int
    stage: int
    tags: int
    ready: str
    bits: int
    keep: str
    resets: frozenset


def encode(args, opts, cfg):
    if cfg.recovery!='eager' or cfg.guard_until is not None or cfg.allow_edge is not None:
        raise ValueError('AS2 requires eager recovery')
    if cfg.keep_slots and not cfg.keep_head or cfg.keep_head and cfg.sink_bits is None:
        raise ValueError('invalid retention')
    base = expected(*args,**opts)
    dates = [str(t) for t,event in enumerate(base['events']) if event[0]=='I']
    keep = 'all' if cfg.keep_slots else 'head' if cfg.keep_head else 'drop'
    return [str(base['cycles']),'/'.join(dates),str(cfg.words),str(cfg.stage),
            str(cfg.reader_tags),cfg.ready,str(cfg.sink_bits or 32),keep,
            '/'.join(map(str,cfg.resets)) or '-']


def decode(meta, integer):
    def dates(raw,limit,maximum):
        values = tuple(integer(x,0,maximum) for x in raw.split('/'))
        if len(values)>limit or any(a>=b for a,b in zip(values,values[1:])):
            raise ValueError('invalid plan dates')
        return values

    cycles = integer(meta[15],1,8192)
    validate_service((meta[20],'1'))
    bits = integer(meta[21])
    if bits not in (8,16,32) or meta[22] not in ('drop','head','all'):
        raise ValueError('invalid sink plan')
    return Plan(cycles,dates(meta[16],8192,cycles-1),integer(meta[17],1,256),
                integer(meta[18],0,1),integer(meta[19],2,4),meta[20],bits,meta[22],
                frozenset(() if meta[23]=='-' else dates(meta[23],256,8191)))


class Producer:
    def __init__(self, plan):
        self.plan = plan
        self.active = {}  # physical tag -> epoch at issue
        self.claimed = set()
        self.complete = set()
        self.epoch = self.sent = self.beats = self.written = self.slip = 0

    def issue(self,t):
        p = self.plan
        if t in p.resets:
            self.epoch += 1
            if p.keep=='drop':
                self.complete.clear()
                self.beats = 0
            elif p.keep=='head':
                self.complete.intersection_update({self.sent})
            self.claimed = self.complete.copy()

        # Sample the word and byte position after reset, before acceptance.
        self.offer = (self.sent, self.beats) if self.sent in self.complete else None
        if self.offer is not None and p.ready[t%len(p.ready)]=='1':
            self.beats += 1
            if self.beats*p.bits==32:
                self.beats = 0
                self.claimed.remove(self.sent)
                self.complete.remove(self.sent)
                self.sent += 1

        # Count local installation dates that have arrived. An accepted
        # installation needs a write or a staging entry by the end of t.
        arrived = self.written
        while arrived<len(p.installs) and p.installs[arrived]+self.slip<=t:
            arrived += 1
        if self.written<arrived and self.written-self.sent<p.words:
            self.written += 1
        if arrived-self.written>p.stage:
            self.slip += 1

        first = self.sent
        while first in self.claimed:
            first += 1
        free = sorted(set(range(p.tags))-self.active.keys())
        if t not in p.resets and first<self.written and len(self.claimed)<2 and free:
            self.active[free[0]] = self.epoch
            self.claimed.add(first)
            return first,free[0]
        return -1,-1

    def retire(self,reply,tag):
        # New data and freed tags become visible on the following edge.
        if tag>=0 and self.active.pop(tag)==self.epoch:
            self.complete.add(reply)

    def done(self,length):
        return length>=self.plan.cycles+self.slip and self.sent==len(self.plan.installs)
