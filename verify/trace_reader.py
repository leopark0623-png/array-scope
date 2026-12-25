"""Verify every trace-reader edge from an issue ledger and immutable input rows."""
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess

BINARY = Path(__file__).resolve().parents[1] / 'build' / 'trace-reader'
FIELDS = 'reset issue issue_tag reply reply_tag stale offer payload sent stored claimed overflow'.split()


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


def pack(fields,last):
    m,k,n,d = fields
    return (((int(last)*256+d)*32+n)*8192+k)*32+m


def check(case, trace):
    """Use sequence numbers and issue epochs instead of a physical slot array."""
    if not isinstance(trace,list):
        raise ValueError('expected a trace')
    count = len(case.records)
    inflight = {}  # physical tag -> due, issue epoch, sequence
    epoch = sent = 0
    attempted = set()
    issued = set()
    complete = set()
    for t,row in enumerate(trace):
        if sent == count and not inflight:
            raise ValueError('extra clock')
        if not isinstance(row,list) or len(row)!=len(FIELDS) or any(type(x)!=int for x in row):
            raise ValueError(f'clock {t} invalid sample')
        free = sorted({0,1}-inflight.keys())
        reset = t in case.resets
        if reset:
            epoch += 1
            complete.clear()
            issued.clear()
        offer = sent if sent in complete else -1
        value = pack(case.records[sent][1],sent==count-1) if offer>=0 else 0
        if offer>=0 and case.ready[t%len(case.ready)]=='1':
            issued.remove(sent)
            complete.remove(sent)
            sent += 1

        due = [(d,tag) for tag,(d,_,_) in inflight.items() if d<=t]
        reply = tag = -1
        stale = overflow = False
        if due:
            _,tag = min(due)
            _,owner,reply = inflight.pop(tag)
            stale = owner!=epoch
            if not stale:
                overflow = len(complete)==case.depth
                if not overflow:
                    complete.add(reply)

        first = sent + len(issued)
        room = len(complete if case.mode=='blind' else issued)<case.depth
        launch = port = -1
        if (not reset and not overflow and free and room and
                (case.mode!='serial' or len(free)==2) and first<count):
            release,_,latency,retry = case.records[first]
            if release<=t:
                launch,port = first,free[0]
                inflight[port] = (t+(retry if first in attempted else latency),epoch,first)
                attempted.add(first)
                issued.add(first)
        expected = [int(reset),launch,port,reply,tag,int(stale),offer,value,sent,
                    len(complete),len(issued),int(overflow)]
        for key,actual,want in zip(FIELDS,row,expected):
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


def batch(cases, binary=BINARY):
    lines = ''.join(case.encode()+'\n' for case in cases)
    out = subprocess.run([binary],input=lines,text=True,capture_output=True,check=True)
    for case,line in zip(cases,out.stdout.splitlines(),strict=True):
        trace = json.loads(line)
        check(case,trace)
        yield trace


def delivery(trace):
    return next((i+1 for i,row in enumerate(trace) if row[7]>=2**31 and row[8]>row[6]),None)
