"""Fixed, launch-only, conservative and tile-aware schedules on identical inputs."""
import json
from pathlib import Path
import sys

from batch_pair import capture
from drain_sweep import PAUSES, stats, workloads
from lookahead import finish
from pin_reference import calendar, OutputCalendar

PAGE = Path(__file__).resolve().parents[1]/'tile-forecast.html'


def run(pairs,pause):
    return [capture(pairs,pause,d,g,matrix=True,drain=True)
            for d,g in ((-1,3),(0,3),(0,6),(0,7))]


def sensitivity(pairs):
    for pause in PAUSES:
        base = capture(pairs,pause,-1,3,matrix=True,drain=True)
        for delay in (0,1,2,4,8):
            rows = capture(pairs,pause,delay,7,matrix=True,drain=True)
            if any(b[2]>base[k][1][2] or b[3]>base[k][1][3] for k,(_,b) in rows.items()):
                raise AssertionError(('delayed selection',pause,delay))
            print(pause,delay,*stats(base,rows),flush=True)


def timeline(job,pause,row):
    a,b = row
    first = calendar(dict(job,commit='1',replacement=(job['a'],job['b'])),a[2]+pause+1)
    reader = OutputCalendar(dict(job,reader_start=b[0]),first)
    events = calendar(dict(job,commit='1',replacement=job['update']),b[0]+1,reader)[3]
    out = []
    beats = dict(b[-1])
    for e in events:
        t = e['cycle']
        if e['panel']=='K':
            break
        operand = e.get('input',e)
        load = operand['panel'] in ('A','B') and job['read'][t%len(job['read'])]=='1'
        write = e['panel']=='C' and job['write'][t%len(job['write'])]=='1'
        out.append([t,e['tile'],operand['panel'] if load else '-',
                    int(load and operand['ready']),int(write),int(write and e['ready']),beats.get(t,-1)])
    if (next(x[0] for x in out if x[3]),out[-1][0])!=b[6:8]:
        raise AssertionError('B2 endpoints')
    return out


def summary(pairs,pause,tables):
    base,launch,old,new = tables
    multi = [k for k in pairs if max(k[-1][0][::2])>2]
    changed = [k for k in multi if base[k][1][6]!=new[k][1][6]]
    # Compare the state immediately before the first eligible store.
    # No earlier write could have created a debt in this product.
    def state(row,key):
        b = row[1]
        events = timeline(pairs[key][1],pause,row)
        t = next(e[0] for e in events if e[4])
        return t,sum(e[3] for e in events if e[0]<t),sum(ok for c,ok in b[-1] if c<t)
    aligned = [k for k in changed if state(base[k],k)==state(new[k],k)]
    for k in aligned:
        if base[k][1][1:3]!=new[k][1][1:3] or base[k][1][7:10]!=new[k][1][7:10]:
            raise AssertionError('converged state diverged')
    return dict(pause=pause,metrics=[list(stats(base,t)) for t in tables],
                multi=len(multi),changed=len(changed),aligned=len(aligned),
                first=sum(base[k][1][4]!=new[k][1][4] for k in pairs),
                joined=sum(base[k][1][4]!=new[k][1][4] and base[k][1][0]==new[k][1][0] for k in pairs))


def sparse():
    # Separate control group. A longer write gap can absorb a shifted load.
    from batch_pair import pulse
    for k,(a,b) in workloads():
        if k[3:6]!=('1','1','1') or max(k[-1][0][::2])<=2:
            continue
        for period in (10,11,12,15,17,21,23):
            for offset in range(period):
                w = pulse(period,offset)
                yield (*k[:4],w,*k[5:]),(a,dict(b,write=w))


def examples(pairs,tables,control=False):
    from drain_sweep import READER, SCALAR, WIDE
    cases = [
        (321,(2,2,(2,3,2),'1110000001','101',READER[2],((2,2,3),(1,1,2)))),
        (376,(3,4,(2,1,2),'1','1',READER[3],((2,2,3),(1,1,2)))),
        (419,(3,4,(2,3,2),'0100011','1',READER[3],(WIDE,SCALAR)))
    ]
    if control:
        cases = [(303,(2,2,SCALAR,'1','0001000000','1',(WIDE,SCALAR)))]
    for clock,key in cases:
        rows = []
        for table in tables:
            a,b = table[key]
            trace = timeline(pairs[key][1],0,(a,b))
            rows.append(dict(end=finish((a,b)),pub=[a[2],*b[:4]],trace=trace))
        yield dict(clock=clock,key=key,rows=rows)


def sync(data,write=False):
    mark = '<script id="dataset" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(mark)
    saved,end = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(head+mark+payload+'</script>'+end,encoding='utf8')
    elif payload!=saved:
        raise AssertionError('stale tile replay')


def experiment(check=None):
    groups,clips = [],[]
    for pause in (*PAUSES,None):
        control = pause is None
        pairs = dict(sparse() if control else workloads())
        tables = run(pairs,pause or 0)
        if check:
            check(pairs,pause or 0,0,tables[3])
        groups.append(summary(pairs,pause or 0,tables))
        if not pause:
            clips.extend(examples(pairs,tables,control))
    return dict(groups=groups,clips=clips)


if __name__=='__main__':
    if '--delays' in sys.argv:
        print('idle delay A_saved producer_losses wins losses hidden worst saved late_readers')
        sensitivity(dict(workloads()))
    else:
        data = experiment()
        for group in data['groups']:
            print(group)
        sync(data,'--write' in sys.argv)
