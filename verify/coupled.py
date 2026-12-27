"""Cross-check clock gating using local installation indices and physical append times."""
from dataclasses import dataclass
from pathlib import Path

from verify.split_k import compare, run, schedule
from verify.trace_reader import RingCase, check, pack

BINARY = Path(__file__).resolve().parents[1]/'build'/'coupled'


@dataclass(frozen=True)
class Capture:
    words: int
    stage: int
    first: int
    retry: int = 1
    ready: str = '1'
    resets: tuple = ()
    reader_tags: int = 2
    recovery: str = "eager"
    guard_until: int | None = None
    allow_edge: int | None = None
    sink_bits: int | None = None
    keep_head: bool = False
    keep_slots: bool = False
    service: tuple | None = None
    peer: tuple | None = None

    def prefix(self):
        edges = ','.join(map(str,schedule(self.resets))) or '-1'
        return self.words,self.stage,self.first,self.retry,self.ready,edges


def verify(job,baseline,cfg,*,installs=None):
    # Local counter equality covers the full event stream, shadow state, writes,
    # partial traffic, final matrix and the position of each producer reset.
    compare(job,baseline)
    trace = job['coupled']
    if not trace or any(len(r)!=22 or any(type(v)!=int for v in r) for r in trace):
        raise ValueError('invalid coupled sample')
    if installs is None:
        installs = [(r[0],tuple(r[8:])) for r in baseline['descriptor_state']
                    if baseline['events'][r[0]][0]=='I']
    appended = [t for t,r in enumerate(trace) if r[12]>=0]
    if len(appended)!=len(installs) or not installs:
        raise ValueError('incomplete capture')

    # With s staging entries, installation i must wait for append i-s.
    # Derive the schedule from this bound instead of simulating a register.
    records = []
    offers,holds,pending = {},set(),{}
    slip = 0
    for i,((local,fields),write) in enumerate(zip(installs,appended,strict=True)):
        start = local+slip
        accept = max(start,appended[i-cfg.stage] if i>=cfg.stage else 0)
        if not start<=accept<=write:
            raise ValueError('append outside installation window')
        word = pack(fields,i==len(installs)-1)
        records.append((start,fields,cfg.first,cfg.retry))
        for t in range(start,accept+1):
            offers[t] = word
        holds.update(range(start,accept))
        for t in range(accept,write):
            pending[t] = word
        slip += accept-start

    # A claimed append time must also be the first legal write, independently
    # checked by the epoch ledger using the reconstructed arrival times.
    case = RingCase(tuple(records),capacity=cfg.words,ready=cfg.ready,resets=cfg.resets)
    if ('service' in job) != (cfg.service is not None):
        raise ValueError('missing or unexpected service samples')
    windows, peer_end = None, 0
    if cfg.peer is not None:
        from verify.two_clients import replay
        windows, peer_end = replay(job, cfg)
    elif 'peer' in job or 'peer_sink' in job or 'peer_storage' in job:
        raise ValueError('unexpected peer')
    waits = check(case,[r[:18] for r in trace],allow_idle=True,reader_tags=cfg.reader_tags,
                  recovery=cfg.recovery,guard_until=cfg.guard_until,allow_edge=cfg.allow_edge,
                  sink_bits=cfg.sink_bits,keep_head=cfg.keep_head,keep_slots=cfg.keep_slots,
                  service=cfg.service,samples=job.get('service'),windows=windows)
    if ('keep_slots' in job) != cfg.keep_slots or job.get('keep_slots', True) is not True:
        raise ValueError('incorrect slot retention contract')
    if ('keep_head' in job) != cfg.keep_head or job.get('keep_head', True) is not True:
        raise ValueError('incorrect sink reset contract')
    if cfg.recovery!='eager':
        if type(job.get('recovery_waits')) is not int or job['recovery_waits']!=waits:
            raise ValueError('wrong recovery wait count')
    elif 'recovery_waits' in job:
        raise ValueError('unexpected recovery wait count')
    publish = baseline['cycles']+slip
    if job['publication_clocks']!=publish:
        raise ValueError('incorrect publication time')
    local = 0
    accepted = []
    last = 0
    for t,r in enumerate(trace):
        advance = int(t<publish and t not in holds)
        if r[18:]!=[local,advance,offers.get(t,0),pending.get(t,0)]:
            raise ValueError(f'clock {t} producer mismatch')
        local += advance
        if r[3]>=0:
            last = t+1
        if r[6]>=0 and r[8]>r[6]:
            accepted.append(r[7])
            last = t+1
    if accepted!=[pack(fields,i==len(installs)-1) for i,(_,fields) in enumerate(installs)]:
        raise ValueError('wrong trace payload')
    if cfg.sink_bits is not None:
        from verify.trace_link import reassemble
        reassemble(job,cfg,accepted)
    elif 'beats' in job or 'sink_bits' in job:
        raise ValueError('unexpected beat trace')
    if len(trace)!=max(publish,last,peer_end) or local!=baseline['cycles']:
        raise ValueError('incorrect joint completion')


def measure(args,opts,baseline,cfg,binary=BINARY):
    job = run(*args,**opts,observe='data',binary=binary,capture=cfg.prefix(),
              reader_tags=cfg.reader_tags,recovery=cfg.recovery,guard_until=cfg.guard_until,
              allow_edge=cfg.allow_edge,sink_bits=cfg.sink_bits,keep_head=cfg.keep_head,
              keep_slots=cfg.keep_slots,service=cfg.service,peer=cfg.peer)
    verify(job,baseline,cfg)
    return job
