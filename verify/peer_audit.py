"""Replay a memory-port capture from issues or a producer plan. Never trust observed winners."""
from dataclasses import dataclass
from itertools import tee
import re

from verify.coupled import Capture
from verify.issue_plan import Producer, decode, encode
from verify.trace_reader import validate_service
from verify.two_clients import predict, validate

LIMIT = 1 << 20
FIELDS = ('request_tag','request_id','trace_grant','queued','due',
          'peer_id','peer_grant','return_id','return_fire','trace_reply','reply_tag',
          'sink_id','word','accepted','live','buffered')
STORAGE = ('released','output_id','output_word')
HEADER = ','.join(('edge','issue','tag',*FIELDS))


@dataclass
class Audit:
    status: str
    edge: int
    changes: dict
    prefix: str


def integer(token, low=0, high=256):
    if re.fullmatch(r'-1|0|[1-9][0-9]{0,9}',token) and low<=int(token)<=high:
        return int(token)
    raise ValueError('invalid integer or range')


def columns(meta):
    header = HEADER+','+','.join(STORAGE) if meta[9]=='buffered' else HEADER
    return header+',reset' if meta[0]=='AS2' and meta[-1]=='reset' else header


def parse(text):
    if len(text)>LIMIT or not text.isascii():
        raise ValueError('expected at most 1 MiB of ASCII')
    lines = text.replace('\r\n','\n').removesuffix('\n').split('\n')
    if len(lines)<3:
        raise ValueError('missing column names or samples')
    meta = lines[0].split(',')
    if len(meta)!={'AS1':15,'AS2':25}.get(meta[0]) or meta[1] not in ('full','prefix'):
        raise ValueError('invalid capture header')
    if lines[1]!=columns(meta) or meta[0]=='AS2' and meta[-1] not in ('ports','reset'):
        raise ValueError('invalid columns or observation mode')
    width = len(lines[1].split(','))
    if integer(meta[2],1,8192)!=len(lines)-2:
        raise ValueError('capture length mismatch')
    pattern = tuple(integer(d,1) for d in meta[10].split('/'))
    peer = (meta[3],integer(meta[4],1,128),integer(meta[5],0,512),pattern[0],
            integer(meta[6],0,128),integer(meta[7],1,8),meta[8],meta[9],pattern)
    if meta[9]=='buffered':
        peer = (*peer[:7],'ordered',pattern,'buffer')
    validate(peer)
    validate_service(tuple(meta[11:13]))
    cfg = Capture(1,0,integer(meta[13],1),integer(meta[14],1),
                  peer=peer,service=tuple(meta[11:13]))
    if meta[0]=='AS2':
        decode(meta,integer)
    rows = []
    for t,line in enumerate(lines[2:]):
        cells = line.split(',')
        if len(cells)!=width or cells[0]!=str(t):
            raise ValueError(f'edge {t} missing or misaligned')
        issue, tag = integer(cells[1],-1,8191), integer(cells[2],-1,3)
        if (issue<0)!=(tag<0):
            raise ValueError(f'edge {t} inconsistent issue pair')
        if meta[0]=='AS2' and meta[-1]=='reset':
            integer(cells[-1],0,1)
        rows.append((issue,tag,[integer(x,-1,4294967295) for x in cells[3:]]))
    return meta,cfg,rows


def pack(meta, rows):
    header = [meta[0],meta[1],str(len(rows)),*meta[3:]]
    lines = [','.join(header),columns(meta)]
    for t,(issue,tag,signals) in enumerate(rows):
        lines.append(','.join(map(str,[t,issue,tag,*signals])))
    return '\n'.join(lines)+'\n'


def export(job,cfg,*,workload=None,record_reset=False):
    if record_reset and workload is None:
        raise ValueError("recorded reset needs a plan")
    validate(cfg.peer)
    mode,count,start,delay,gap,depth,ready,order,pattern = cfg.peer[:9]
    storage = job.get('peer_storage')
    if len(cfg.peer)==10:
        order = 'buffered'
        if type(storage) is not list or len(storage)!=len(job['coupled']):
            raise ValueError('missing storage samples')
    elif 'peer_storage' in job:
        raise ValueError('unexpected storage samples')
    meta = ['AS1','full','',mode,str(count),str(start),str(gap),str(depth),ready,order,
            '/'.join(map(str,pattern)),*cfg.service,str(cfg.first),str(cfg.retry)]
    if workload is not None:
        meta[0] = 'AS2'
        meta.extend(encode(*workload,cfg))
        meta.append('reset' if record_reset else 'ports')
    rows = []
    for r,s,p,h in zip(job['coupled'],job['service'],job['peer'],job['peer_sink'],strict=True):
        if len(r)!=22 or len(s)!=5 or len(p)!=4 or len(h)!=5:
            raise ValueError('invalid sample width')
        signals = [*s,*p,*r[3:5],*h]
        if storage is not None:
            signals.extend(storage[len(rows)])
        if record_reset:
            signals.append(r[0])
        rows.append((r[1],r[2],signals))
    text = pack(meta,rows)
    parse(text)
    return text


def audit(text):
    meta,cfg,rows = parse(text)
    producer = Producer(decode(meta,integer)) if meta[0]=='AS2' else None

    fields = ('issue','tag',*FIELDS)
    if len(cfg.peer)==10:
        fields += STORAGE
    if producer and meta[-1]=='reset':
        fields += ('reset',)
    # Consume both iterators in lockstep. Each issue depends on all prior
    # predicted replies. No input from the measured ports drives AS2.
    launches,issues = tee(producer.issue(t) if producer else (i,tag)
                          for t,(i,tag,_) in enumerate(rows))
    for t,(launch,(s,p,r,h,drained)) in enumerate(zip(launches,predict(issues,cfg,storage=True),strict=True)):
        if producer:
            producer.retire(*r)
        issue,tag,signals = rows[t]
        want = [*launch,*s,*p,*r,*h]
        if producer and meta[-1]=='reset':
            want.append(int(t in producer.plan.resets))
        pairs = zip(fields,want,[issue,tag,*signals],strict=True)
        changes = {key:[a,b] for key,a,b in pairs if a!=b}
        if changes:
            # Keep configuration and every input through the first bad edge.
            meta[1] = 'prefix'
            return Audit('mismatch',t,changes,pack(meta,rows[:t+1]))
    if meta[1]=='full' and (not drained or producer and not producer.done(len(rows))):
        raise ValueError('full capture ends with outstanding work')
    return Audit('match' if meta[1]=='full' else 'prefix',len(rows)-1,{},'')
