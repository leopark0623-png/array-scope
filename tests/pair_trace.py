"""Compare dense stream B offers in absolute time, including held bytes."""
import argparse
import json
from itertools import zip_longest
from pathlib import Path

from pin_reference import OutputCalendar, calendar
from retry import drive, fixture
from test_batch_pair import fixed, model
from test_retry import EDGE

FIELDS = 'clock generation panel tile offset ready byte input input_tile input_offset input_ready input_byte'.split()
HEADER = ','.join(FIELDS)
PAGE = Path(__file__).resolve().parents[1]/'byte-replay.html'


def channel(e):
    if not e:
        return ['-',-1,0,0,-1]
    return [e['panel'],e['target'],e['offset'],int(e['ready']),int(e['data'] or '-1',16)]


def reference(job,start):
    """The caller supplies the launch edge. Model all three products."""
    reader = None
    rows = []
    for i,inputs in enumerate(((job['a'],job['b']),job['update'],job['replacement'])):
        seg = calendar(dict(job,replacement=inputs,commit='00100000'),start,reader)
        for e in seg[3]:
            rows.append([e['cycle'],i,*channel(e),*channel(e.get('input'))])
        start = rows[-1][0]+1
        if i==0:
            reader = OutputCalendar(dict(job,reader_start=start-1),seg)
    return rows


def parse(text):
    lines = text.splitlines()
    if not lines or lines[0]!=HEADER or len(lines)==1:
        raise ValueError('expected header and at least one clock')
    rows = []
    for n,line in enumerate(lines[1:],2):
        fields = line.split(',')
        if len(fields)!=12:
            raise ValueError(f'line {n} needs 12 fields')
        row = []
        for j,v in enumerate(fields):
            if j in (2,7):
                if v not in ('-','A','B','C','K'):
                    raise ValueError(f'unknown panel on line {n}')
                row.append(v)
            else:
                if not v or len(v)>10 or not v.isascii() or not (v.isdecimal() or v=='-1'):
                    raise ValueError(f'unknown {FIELDS[j]} on line {n}')
                row.append(int(v))
        if row[0]<0 or row[1] not in range(3):
            raise ValueError(f'invalid clock or generation on line {n}')
        for j in (2,7):
            panel,tile,offset,ready,byte = row[j:j+5]
            if (ready not in (0,1) or offset<0 or
                (panel in ('A','B','C') and (tile<0 or not 0<=byte<=255)) or
                (panel in ('-','K') and (tile,offset,byte)!=(-1,0,-1)) or
                (panel=='-' and ready) or (j==7 and panel in ('C','K'))):
                raise ValueError(f'invalid channel on line {n}')
        if rows and row[0]!=rows[-1][0]+1:
            raise ValueError(f'expected clock {rows[-1][0]+1} on line {n}')
        rows.append(row)
    return rows


def csv(rows):
    return HEADER+'\n'+''.join(','.join(map(str,r))+'\n' for r in rows)


def difference(expected,actual):
    for x,y in zip_longest(expected,actual):
        if x is None or y is None or x[0]!=y[0]:
            return [min(z[0] for z in (x,y) if z),'coverage',x and x[0],y and y[0]]
        for name,want,got in zip(FIELDS,x,y):
            if want!=got:
                return [x[0],name,want,got]
    return None


def collect(pair,pause,release):
    a,b = pair
    traces = {}
    rows,logs,info = drive({0:pair,1:pair},pause,{0:release,1:release},5,True,traces)
    left,right = rows[1]
    hint,_,_,ready,target,arm,used = info[1][12:19]
    if arm!=hint or used!=int(target>=0):
        raise AssertionError('unexpected training result')
    start = left[2]+pause+1
    observed = parse(HEADER+'\n'+'\n'.join(traces[1]))
    expected = reference(b,start)
    diff = difference(expected,observed)
    if diff:
        raise AssertionError((diff,expected[diff[0]-start],observed[diff[0]-start]))
    if right!=model(b,start,lambda i,t:fixed(t),allow_retired=True,drain=True):
        raise AssertionError('reader or publication mismatch')
    return dict(release=release,arm=arm,target=target,ready=ready,publish=left[2],
                finish=max(right[2:4]),trials=logs[1],rows=observed)


def demo():
    _,(a,b),pause,_,_ = fixture(EDGE)
    jobs = [
        (b,532),
        (dict(b,read='10100000011'),532),
        (dict(b,a=[[-127,127],[0,13]]),532),
        (b,147),
        (b,148),
    ]
    return [collect((a,j),pause,t) for j,t in jobs]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export',type=Path)
    parser.add_argument('--compare',type=Path)
    args = parser.parse_args()
    runs = demo()
    if args.export:
        args.export.mkdir(exist_ok=True,parents=True)
        for name,run in zip(('baseline','grant','payload','early','late'),runs):
            with (args.export/(name+'.csv')).open('x') as out:
                out.write(csv(run['rows']))
    if args.compare:
        try:
            diff = difference(runs[0]['rows'],parse(args.compare.read_text()))
        except (ValueError,OSError) as ex:
            parser.error(str(ex))
        print(json.dumps(diff) if diff else 'match')
        return int(diff is not None)
    for run in runs:
        print(run['release'],run['publish'],run['finish'],difference(runs[0]['rows'],run['rows']))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
