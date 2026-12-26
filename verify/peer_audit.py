"""Replay a memory-port capture from its issue inputs. Never trust observed winners."""
from dataclasses import dataclass
import re

from verify.coupled import Capture
from verify.trace_reader import validate_service
from verify.two_clients import predict, validate

LIMIT = 1 << 20
FIELDS = ('request_tag','request_id','trace_grant','queued','due',
          'peer_id','peer_grant','return_id','return_fire','trace_reply','reply_tag',
          'sink_id','word','accepted','live','buffered')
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


def parse(text):
    if len(text)>LIMIT or not text.isascii():
        raise ValueError('expected at most 1 MiB of ASCII')
    lines = text.replace('\r\n','\n').removesuffix('\n').split('\n')
    if len(lines)<3 or lines[1]!=HEADER:
        raise ValueError('missing column names or samples')
    meta = lines[0].split(',')
    if len(meta)!=15 or meta[0]!='AS1' or meta[1] not in ('full','prefix'):
        raise ValueError('invalid AS1 header')
    if integer(meta[2],1,8192)!=len(lines)-2:
        raise ValueError('capture length mismatch')
    pattern = tuple(integer(d,1) for d in meta[10].split('/'))
    peer = (meta[3],integer(meta[4],1,128),integer(meta[5],0,512),pattern[0],
            integer(meta[6],0,128),integer(meta[7],1,8),meta[8],meta[9],pattern)
    validate(peer)
    validate_service(tuple(meta[11:13]))
    cfg = Capture(1,0,integer(meta[13],1),integer(meta[14],1),
                  peer=peer,service=tuple(meta[11:13]))
    rows = []
    for t,line in enumerate(lines[2:]):
        cells = line.split(',')
        if len(cells)!=19 or cells[0]!=str(t):
            raise ValueError(f'edge {t} missing or misaligned')
        issue, tag = integer(cells[1],-1,8191), integer(cells[2],-1,3)
        if (issue<0)!=(tag<0):
            raise ValueError(f'edge {t} inconsistent issue pair')
        rows.append((issue,tag,[integer(x,-1,4294967295) for x in cells[3:]]))
    return meta,cfg,rows


def pack(meta, rows):
    header = [meta[0],meta[1],str(len(rows)),*meta[3:]]
    lines = [','.join(header),HEADER]
    for t,(issue,tag,signals) in enumerate(rows):
        lines.append(','.join(map(str,[t,issue,tag,*signals])))
    return '\n'.join(lines)+'\n'


def export(job,cfg):
    mode,count,start,delay,gap,depth,ready,order,pattern = cfg.peer
    validate(cfg.peer)
    meta = ['AS1','full','',mode,str(count),str(start),str(gap),str(depth),ready,order,
            '/'.join(map(str,pattern)),*cfg.service,str(cfg.first),str(cfg.retry)]
    rows = []
    for r,s,p,h in zip(job['coupled'],job['service'],job['peer'],job['peer_sink'],strict=True):
        if len(r)!=22 or len(s)!=5 or len(p)!=4 or len(h)!=5:
            raise ValueError('invalid sample width')
        rows.append((r[1],r[2],[*s,*p,*r[3:5],*h]))
    text = pack(meta,rows)
    parse(text)
    return text


def audit(text):
    meta,cfg,rows = parse(text)
    issues = ((i,tag) for i,tag,_ in rows)
    for t,(s,p,r,h,drained) in enumerate(predict(issues,cfg)):
        changes = {key:[a,b] for key,a,b in zip(FIELDS,s+p+r+h,rows[t][2],strict=True) if a!=b}
        if changes:
            # Keep configuration and every input through the first bad edge.
            meta[1] = 'prefix'
            return Audit('mismatch',t,changes,pack(meta,rows[:t+1]))
    if meta[1]=='full' and not drained:
        raise ValueError('full capture ends with outstanding work')
    return Audit('match' if meta[1]=='full' else 'prefix',len(rows)-1,{},'')
