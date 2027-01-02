"""Check a common clock range from the last A commit offer to B reader release."""
import argparse
import json
from functools import lru_cache
from itertools import zip_longest
from pathlib import Path

from pair_trace import EDGE, FIELDS, PAGE, drive, fixed, fixture, model, reference
from test_model import matmul

LATE = '861456 390 12 2 1 2 000001110 111100011010011000011000 000000010000000000000000000000 3 2 1 2 2 1 0 391 385 -1'
COLUMNS = ['clock','stage',*FIELDS[1:],'owner','visible','index','word','accepted','held']
IDLE = [-1,'-',-1,0,0,-1,'-',-1,0,0,-1]
EMPTY = [-1,-1,-1,0,0,0]


def decode(line):
    raw = line.split(',')
    if len(raw)!=len(COLUMNS) or raw[1] not in ('A','pause','B','drain'):
        raise ValueError('invalid handoff record')
    if raw[3] not in ('-','A','B','C','K') or raw[8] not in ('-','A','B'):
        raise ValueError('unknown panel')
    for j,s in enumerate(raw):
        if j not in (1,3,8):
            if len(s)>11 or not s.isascii() or not s.removeprefix('-').isdecimal():
                raise ValueError('invalid '+COLUMNS[j])
            raw[j] = int(s)
    if raw[0]<0 or any(raw[j] not in (0,1) for j in (6,11,17)):
        raise ValueError('invalid clock or handshake')
    return raw


@lru_cache(None)
def fixed_left(context):
    from retry import sources
    return model(sources()[context],0,lambda i,t:fixed(t),drain=True)


def expected(left,job,pause,target):
    # Use only the selected controller target as a stimulus. Derive the
    # actual publication, gap and B origin without reading their timestamps.
    arm = left[9]+2
    end = target if arm<=target<fixed(arm) else fixed(arm)
    start = end+pause+1
    rows = [[t,'A',2,'K',-1,0,int(t==end),-1,*IDLE[6:],*EMPTY]
            for t in range(arm-1,end+1)]
    rows.extend([t,'pause',*IDLE,*EMPTY] for t in range(end+1,start))
    b = reference(job,start)
    times = model(job,start,lambda i,t:fixed(t),allow_retired=True,drain=True)
    words = [v for row in matmul(job['a'],job['b']) for v in row]
    grants = dict(times[-1])
    offset = 0
    for t in range(start,max(times[2:4])+1):
        read = EMPTY
        if times[0]<=t<=times[3]:
            # The read samples the latest publication on this edge, but
            # remains bound to generation zero until its last transfer.
            visible = int(t>=times[1])+int(t>=times[2])
            accepted = grants.get(t,0)
            held = 4*len(words) if visible and t<times[3] else 0
            read = [0,visible,offset,words[offset],accepted,held]
            offset += accepted
        if t<=times[2]:
            rows.append([t,'B',*b[t-start][1:],*read])
        else:
            rows.append([t,'drain',*IDLE,*read])
    if offset!=len(words):
        raise AssertionError('incomplete reference read')
    return rows


def first(want,got):
    for i,(x,y) in enumerate(zip_longest(want,got)):
        if x is None or y is None or x[0]!=y[0]:
            a,b = x and x[0],y and y[0]
            return [i,min(v for v in (a,b) if v is not None),'coverage',a,b]
        for name,a,b in zip(COLUMNS,x,y):
            if a!=b:
                return [i,x[0],name,a,b]
    return None


def capture(line=LATE,phase=None,release=None,pause=None):
    key,(a,b),gap,r,_ = fixture(line)
    if phase is not None:
        if not 0<=phase<30:
            raise ValueError('phase outside 0..29')
        b = dict(b,reader_ready='0'*phase+'1'+'0'*(29-phase))
    gap = gap if pause is None else pause
    r = r if release is None else release
    traces = {}
    rows,_,info = drive(dict.fromkeys((0,1),(a,b)),gap,{0:r,1:r},5,True,traces,True)
    left = fixed_left(key[:2])
    target = info[1][16]
    observed = [decode(line) for line in traces[1]]
    diff = first(expected(left,b,gap,target),observed)
    if diff:
        raise AssertionError((key[-1],diff))
    x,y = rows[1]
    return observed,dict(publish=x[2],launch=x[2]+gap+1,commit=y[2],release=y[3],
                         finish=max(y[2:4]),lost=[t for t,v in y[-1] if not v],
                         taken=[t for t,v in y[-1] if v])


def sweep():
    return [capture(phase=i)[1] for i in range(30)]


def save(path,rows):
    with path.open('x') as out:
        print(*COLUMNS,sep=',',file=out)
        for row in rows:
            print(*row,sep=',',file=out)


def load(path):
    with path.open() as src:
        if src.readline().rstrip('\n')!=','.join(COLUMNS):
            raise ValueError('unexpected handoff header')
        return [decode(line.rstrip('\n')) for line in src]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--export',type=Path)
    cli.add_argument('--compare',type=Path,help='compare against phase 8')
    cli.add_argument('--prefix',type=Path,help='write through the first difference')
    args = cli.parse_args()
    if args.prefix and not args.compare:
        cli.error('--prefix needs --compare')
    if args.compare:
        base,_ = capture(phase=8)
        try:
            observed = load(args.compare)
        except (ValueError,OSError) as ex:
            cli.error(str(ex))
        diff = first(base,observed)
        if diff and args.prefix:
            n = diff[0]+1
            with args.prefix.open('x') as out:
                json.dump(dict(columns=COLUMNS,difference=diff,expected=base[:n],actual=observed[:n]),out)
        print(json.dumps(diff) if diff else 'match')
        return int(diff is not None)
    if args.export:
        args.export.mkdir(exist_ok=True,parents=True)
        for i in (8,9):
            save(args.export/f'phase-{i}.csv',capture(phase=i)[0])
    print(json.dumps(sweep(),separators=(',',':')))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
