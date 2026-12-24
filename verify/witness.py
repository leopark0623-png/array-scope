"""Save and replay a shaped watch capture at its first divergent record."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from .edges import require
from .watch import Case, check, predict


def parse(line):
    """Read the canonical finite-link subset printed by Case.line()."""
    require(type(line) is str,'expected one watch stimulus')
    require('\n' not in line.rstrip('\n') and line.count('\n')<=1 and '\r' not in line,
            'expected one watch stimulus')
    f = line.split()
    require(len(f)>=27,'missing shaped stimulus')
    feedback = int(f[11][-1]) if f[11].endswith(('_fb0','_fb1')) else -1
    base = f[11][:-4] if feedback>=0 else f[11]
    mode = base.removesuffix('_rr')
    policy = mode.removesuffix('_cap')
    m,k,n = map(int,f[23:26])
    data = ()
    sink = ()
    bursts = ()
    offset = 27
    if f[27:28]==['sink']:
        require(len(f)>=31,'incomplete sink')
        sink = (int(f[28]),int(f[29]),f[30])
        offset = 31
        if f[31:32]==['burst']:
            require(len(f)>=33 and 1<=int(f[32])<=256,'invalid burst count')
            offset = 33+int(f[32])
            require(len(f)>=offset,'truncated burst list')
            bursts = tuple(map(int,f[33:offset]))
    if len(f)>offset:
        size = (m+n)*k
        require(f[offset]=='data' and size>0 and len(f)==offset+1+3*size,'bad block length')
        data = tuple(tuple(map(int,f[i:i+size])) for i in range(offset+1,len(f),size))
    c = Case(int(f[0]),int(f[1]),f[2],int(f[3]),int(f[4]),f[5],f[6],
             *map(int,f[7:11]),int(f[12]),int(f[13]),True,
             '' if policy=='early' else policy,int(f[15]),mesh=True,
             shift=int(f[18]),oldest=f[19]!='fifo',
             timing='direct' if f[19] in ('fifo','oldest') else f[19],
             depth=int(f[20]),width=int(f[21]),shape=(m,k,n),
             skew='auto' if f[26]=='auto' else int(f[26]),data=data,
             combined=mode!=policy,alternate_tags=mode!=base,feedback=feedback,sink=sink,bursts=bursts)
    require(c.depth and c.stalls>=0 and c.line().split()==f,'unsupported watch mode')
    return c


def route(c):
    """Walk tile origins in snake order. A and B have separate bank ports."""
    m,k,n = c.shape
    for i in range(0,m,2):
        cols = range(0,n,2)
        for j in (cols if i%4==0 else reversed(cols)):
            h,w = min(2,m-i),min(2,n-j)
            for wave in range(k+max(h,w)-1):
                lanes = []
                for lane in range(4):
                    side,pos = divmod(lane,2)
                    q = wave-pos
                    if pos >= (w if side else h) or not 0<=q<k:
                        continue
                    if side:
                        name,row,col,x = 'B',q,j+pos,q*w+pos
                        bank = x%4
                    else:
                        name,row,col,x = 'A',i+pos,q,pos*k+q
                        if c.skew=='auto':
                            bit = (k-1)&-(k-1)
                            bank = (x+int(bit>=4 and bool(x&bit)))%4
                        else:
                            bank = (x+c.skew*(x//4))%4
                    lanes.append(dict(lane=lane,matrix=name,row=row,col=col,bank=bank))
                spill = None
                if h==2 and 0<wave<k and lanes[0]['bank']==lanes[1]['bank']:
                    spill = lanes.pop(1)
                yield dict(tile=[i,j],extent=[h,w],wave=wave,round=0,lanes=lanes)
                if spill:
                    yield dict(tile=[i,j],extent=[h,w],wave=wave,round=1,lanes=[spill])


def origins(c,records, *, packed=False):
    """Annotate the reference stream only. Never follow a damaged observed ID."""
    g = t = returns = 0
    work = route(c)
    ids,slots,read,ready,copies = {},{},{},{},{}
    fifo = deque()
    active = None
    remaining = 0
    for line in records:
        op,*fields = line.split()
        origin = None
        if op=='issue':
            key = tuple(map(int,fields))
            origin = dict(job=g,issued=t,wire=list(key),previous_id=ids.get(key),
                          previous_slot=slots.get(key[:2]),**next(work))
            require(key not in read and key not in ready and key not in copies,'live ID reused')
            ids[key] = slots[key[:2]] = t
            read[key] = origin
            if not c.oldest:
                fifo.append(origin)
        elif op in ('grant','select'):
            origin = read[tuple(map(int,fields))]
            if op=='select':
                require(not remaining,'overlapping selections')
                active = origin
                remaining = len(active['lanes']) + int(packed)
        elif op=='beat':
            if not c.oldest and not remaining:
                active = fifo.popleft()
                remaining = len(active['lanes']) + int(packed)
            origin = active
            size = int(fields[0])
            require(0<size==min(remaining,c.width),'wrong beat size')
            remaining -= size
        elif op in ('take','hold','old','drop','hold-copy','discard'):
            key = tuple(map(int,fields[:3]))
            origin = (copies if op in ('hold-copy','discard') else read)[key]
            require([x['lane'] for x in origin['lanes']]==list(map(int,fields[3::2])),
                    'predicted lane route differs')
            if op in ('take','drop'):
                del read[key]
                if returns<2:
                    copies[key] = origin
                returns += 1
                if op=='take':
                    ready[key] = origin
            elif op=='discard':
                del copies[key]
        elif op=='collect':
            origin = ready.pop(tuple(map(int,fields)))
        yield t,g,origin
        if op=='reset':
            ready.clear()
            g += 1
            work = route(c)
        if op in ('reset','tick','tail'):
            t += 1


def difference(expected,observed,origin):
    if expected is None or observed is None:
        return 'extra record' if expected is None else 'missing record'
    a,b = expected.split(),observed.split()
    if not b or a[0]!=b[0]:
        return 'event'
    if len(a)!=len(b):
        return 'field count'
    if a==b:
        return 'spacing'
    i = next(i for i,(x,y) in enumerate(zip(a,b)) if x!=y)
    if a[0]=='end':
        return 'publication' if i==1 else 'matrix'
    if a[0]=='beat':
        return 'bytes' if i==1 else 'occupancy'
    if origin:
        if i<=3:
            return ('tag','slot','sequence')[i-1]
        return 'lane' if i%2==0 else 'value'
    return 'control'


def digest(lines):
    return hashlib.sha256(json.dumps(lines,separators=(',',':')).encode()).hexdigest()


def diagnose(c,observed):
    """Encode one contiguous replacement, retaining all later divergences."""
    ref = list(predict(c))
    require(ref[-1].startswith('end '),'need an admitted reference run')
    require(type(observed) is list and all(type(x) is str and '\n' not in x and '\r' not in x
                                           for x in observed),'expected capture lines')
    if ref==observed:
        return None
    limit = min(len(ref),len(observed))
    start = next((i for i in range(limit) if ref[i]!=observed[i]),limit)
    suffix = 0
    while suffix<limit-start and ref[-1-suffix]==observed[-1-suffix]:
        suffix += 1
    expected = ref[start] if start<len(ref) else None
    got = observed[start] if start<len(observed) else None
    transfers = {}
    for i,(t,g,owner) in enumerate(origins(c,ref)):
        if i==start:
            break
        if ref[i].startswith(('drop ','take ')):
            transfers[owner['issued']] = dict(edge=t,job=owner['job'],event=ref[i])
    # Extra records after end have no request owner.
    if expected is None:
        owner = None
    first = dict(record=start,edge=t,job=g,expected=expected,observed=got,
                 field=difference(expected,got,owner),reference_request=owner)
    if owner:
        first['previous_transfer'] = transfers.get(owner['previous_id'])
    if first['field'] in ('lane','value'):
        a,b = expected.split(),got.split()
        offset = next(j for j,(x,y) in enumerate(zip(a,b)) if x!=y)
        first['reference_lane'] = int(a[offset-offset%2])
    return dict(schema='arrayscope.watch.v1',stimulus=c.line().strip(),
                baseline=digest(ref),capture=digest(observed),first=first,
                remove=len(ref)-start-suffix,insert=observed[start:len(observed)-suffix])


def restore(doc,binary):
    """Recompute both baselines and reject stale or inconsistent annotations."""
    require(type(doc) is dict and doc.get('schema')=='arrayscope.watch.v1','bad witness format')
    c = parse(doc.get('stimulus'))
    require(type(doc.get('first')) is dict,'missing diagnostic')
    pos,n,insert = doc['first'].get('record'),doc.get('remove'),doc.get('insert')
    require(type(pos) is int and type(n) is int and min(pos,n)>=0 and type(insert) is list,
            'invalid edit')
    ref = list(predict(c))
    require(pos+n<=len(ref) and digest(ref)==doc.get('baseline'),'reference drift')
    observed = ref[:pos]+insert+ref[pos+n:]
    require(digest(observed)==doc.get('capture'),'capture drift')
    require(json.dumps(diagnose(c,observed),sort_keys=True)==json.dumps(doc,sort_keys=True),
            'inconsistent witness')
    fresh = subprocess.check_output([binary],input=c.line(),text=True,timeout=30).splitlines()
    check(c,fresh)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action',required=True)
    compare = sub.add_parser('compare')
    compare.add_argument('stimulus',type=Path)
    compare.add_argument('trace',type=Path)
    replay = sub.add_parser('replay')
    replay.add_argument('file',type=Path)
    args = parser.parse_args()
    try:
        if args.action=='compare':
            c = parse(args.stimulus.read_text(encoding='utf-8'))
            raw = args.trace.read_text(encoding='utf-8')
            lines = raw.split('\n') if raw else []
            if lines and raw.endswith('\n'):
                lines.pop()
            doc = diagnose(c,lines)
            if doc is None:
                print('Matched reference',file=sys.stderr)
                return 0
            print(json.dumps(doc,indent=2))
            return 1
        doc = json.loads(args.file.read_text(encoding='utf-8'))
        binary = Path(__file__).resolve().parents[1]/'build/watch'
        for line in restore(doc,binary):
            print(line)
        return 0
    except (ValueError,OSError,subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__=='__main__':
    sys.exit(main())
