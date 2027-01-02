"""Compare four schedules on identical paired streams and export the dashboard."""
import json
from pathlib import Path
import sys

from batch_pair import capture
from drain_sweep import PAUSES, SUFFIX, stats, workloads

PAGE = Path(__file__).resolve().parents[1]/'lookahead.html'


def run(pairs,pause,delay=0):
    return [capture(pairs,pause,d,g,matrix=True,drain=True)
            for d,g in ((-1,3),(delay,3),(delay,5),(delay,6))]


def finish(row):
    return max(row[1][2:4])


def summary(tables):
    base,launch,drain,finite = tables
    def witness(key):
        gap,phase,first,r,w,u,_ = key
        rows = []
        for table in tables:
            a,b = table[key]
            rows.append([a[2],*b[:4],finish(table[key]),list(map(list,b[-1]))])
        return dict(gap=gap,phase=phase,first=list(first),read=r,write=w,reader=u,rows=rows)
    win = max(base,key=lambda k:finish(drain[k])-finish(finite[k]))
    risk = max(base,key=lambda k:finish(launch[k])-finish(base[k]))
    return dict(count=len(base),metrics=[list(stats(base,t)) for t in tables],
                gain=witness(win),loss=witness(risk))


def groups(pause,tables):
    for suffix in SUFFIX:
        subset = [{k:v for k,v in t.items() if k[-1]==suffix} for t in tables]
        yield dict(pause=pause,shapes=list(map(list,suffix)),**summary(subset))


def sync(data,write=False):
    mark = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(mark)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+mark+payload+'</script>'+end,encoding='utf8')
    elif payload!=saved:
        raise AssertionError('stale lookahead dashboard')


def sensitivity(pairs):
    for pause in PAUSES:
        base = capture(pairs,pause,-1,3,matrix=True,drain=True)
        for delay in (0,1,2,4,8):
            rows = capture(pairs,pause,delay,6,matrix=True,drain=True)
            if any(b[2]>base[k][1][2] or b[3]>base[k][1][3] for k,(_,b) in rows.items()):
                raise AssertionError(('delayed selection',pause,delay))
            print(pause,delay,*stats(base,rows),flush=True)


if __name__=='__main__':
    pairs = dict(workloads())
    if '--delays' in sys.argv:
        print('idle delay A_saved producer_losses wins losses hidden worst saved late_readers')
        sensitivity(pairs)
        sys.exit(0)
    data = []
    for pause in PAUSES:
        tables = run(pairs,pause)
        data.extend(groups(pause,tables))
        print(pause,summary(tables)['metrics'],flush=True)
        print('slower than phase + drain',sum(finish(tables[3][k])>finish(tables[2][k])
                                              for k in pairs),flush=True)
    sync(data,'--write' in sys.argv)
