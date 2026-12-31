"""Drive timer responses across client resets, then replay the actual pause policy."""
from pathlib import Path
import json
import subprocess
import sys

if __name__ == '__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from examples.late_read import PAIR, ROOT, calendar, observe, replay, stationary, table, timeline

BINARY = ROOT/'build/timer-fifo'


def run(streams, binary=None):
    text = ''.join(str(depth)+' '+ ' '.join(' '.join(map(str,event)) for event in events)+'\n'
                   for depth,events in streams)
    raw = subprocess.check_output([binary or BINARY],input=text,text=True)
    blocks = raw.split('end\n')
    if blocks.pop() or len(blocks)!=len(streams):
        raise ValueError('bad stream count')
    return [[tuple(map(int,line.split())) for line in block.splitlines()] for block in blocks]


def schedule(c,case):
    p,a,b = case
    rows = calendar(c,0,a,b)
    prefix = timeline(rows,p,True,(20,47,55))
    return (observe(c,p,a,b),prefix[50][2]+1-p,prefix[54][2]-prefix[50][2])


def stimulus(old,new,resets,opening):
    # The service clock continues through resets. Align each cold launch
    # with the same phase in the 2112-clock calendar, after the reset edge.
    events = {}
    start = 0
    for _ in range(resets):
        capture = start+old[1]
        events[capture] = (0,0,old[0][-1],0)
        events[capture+1] = (1,1,-1,0)
        start = ((capture+2+2111)//2112)*2112
    capture = start+new[1]
    deadline = capture+new[2]
    for edge in sorted({capture,deadline,*range(capture+opening,capture+opening+5)}):
        events[edge] = (0,int(capture+opening<=edge<capture+opening+5),
                        new[0][-1] if edge==capture else -1,int(edge==deadline))
    last = -1
    stream = []
    for edge,(reset,ready,value,due) in sorted(events.items()):
        stream.append((edge-last-1,reset,ready,value,due))
        last = edge
    return stream,capture


def evaluate(c,settings):
    schedules = [schedule(c,case) for case in PAIR]
    streams,meta = [],[]
    for final,resets,depth,opening in settings:
        new = schedules[final]
        stream,origin = stimulus(schedules[1-final],new,resets,opening)
        streams.append((depth,stream))
        meta.append((final,resets,depth,opening,new,origin))
    results,records = [],[]
    for item,rows in zip(meta,run(streams),strict=True):
        final,resets,depth,opening,(reports,_,due),origin = item
        stored = next(row[5] for row in rows if row[0]==origin)
        consumed = [r for r in rows if r[4]]
        if len(consumed)>1:
            raise ValueError('multiple deliveries')
        safe = consumed[0][2] if consumed else -1
        # Negative control. Keep admission and transfer order identical.
        # A controller trusting only one tag bit takes the first match.
        naive = next((value for t,tag,value,take,*_ in rows
                      if stored and origin<t<=origin+due and take and tag==resets%2),-1)
        for value in (safe,naive):
            records.append((*reports[:4],51,value))
        results.append(dict(final=final,resets=resets,depth=depth,opening=opening,
                            due=due,stored=stored,sample=reports[-1],safe=safe,naive=naive,
                            edges=[[t-origin,*fields] for t,*fields in rows if t>=origin]))
    plans = iter(replay(c,records))
    for r in results:
        p,a,b = PAIR[r['final']]
        for name in ('safe','naive'):
            plan = next(plans)
            jobs = timeline(calendar(c,0,a,b),p,True,plan)
            r[name+'_pause'] = plan[-1]
            r[name+'_total'] = jobs[-1][2]+1-p
    return results


def dataset(c):
    settings = []
    for i,case in enumerate(PAIR):
        due = schedule(c,case)[2]
        for resets in range(5):
            for depth in range(1,5):
                for opening in (0,1,due-2,due-1,due,due+1):
                    settings.append((i,resets,depth,opening))
    return evaluate(c,settings)


if __name__=='__main__':
    rows = dataset((table(),stationary()))
    if sys.argv[1:]==['--json']:
        print(json.dumps(rows,separators=(',',':')))
    elif not sys.argv[1:]:
        print('final resets depth first_ready sample owner_read tag_read owner_clocks tag_clocks')
        for row in rows:
            if row['resets']==2 and row['opening']==1:
                print(*(row[k] for k in ('final','resets','depth','opening','sample','safe',
                                         'naive','safe_total','naive_total')))
        print(len(rows),'cases,',sum(r['safe']!=r['naive'] for r in rows),'different deliveries,',
              sum(r['safe_pause']!=r['naive_pause'] for r in rows),'different decisions')
    else:
        sys.exit('usage: timer_fifo.py [--json]')
