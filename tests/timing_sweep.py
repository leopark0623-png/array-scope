"""Regenerate the timing inspector from C++ and check all mask phases."""
from collections import Counter
import json
import sys

from pin_reference import check
from test_stream_pins import demo
from bank_timing import workload, TIMINGS


def timeline(run):
    # Store gaps implicitly. Each interval starts with the first read and
    # ends at acceptance. Return rows come from the actual payload boundary.
    offers = [[start,t] for t,g,start,tile,off in run['offers'] if run['trace'][t]['ready']]
    assert len(offers)==2
    issues = {t:[w for w in (u,v) if w>=0] for t,g,i,x,n,u,v in run['collections']}
    returns = {}
    for t,q,g,i,w,b,a,z,v in run.get('bank_returns',[]):
        returns.setdefault(t,[]).append(w)
    plan = []
    start = min(issues)
    for offer,fire in offers:
        plan.append([[issues[t],returns.get(t,[])] for t in range(start,offer+1)])
        start = fire+1
    assert start+1==len(run['trace'])
    return plan,[min(issues),offers,len(run['trace'])]


def generate():
    data = {}
    for layout in ('stripe','linear'):
        rows = []
        plans = {}
        savings = Counter()
        for n in range(1,128):
            mask = format(n,'07b')
            row = []
            for i,timing in enumerate(TIMINGS):
                j = workload(mask,timing,layout)
                r = demo.capture(**j)
                check(j,r)
                plan,events = timeline(r)
                if plans.setdefault(i,plan)!=plan:
                    raise AssertionError('mask-dependent read order')
                row.append(events)
            direct,serial,pipeline = [x[-1] for x in row]
            if not direct<=pipeline<=serial:
                raise AssertionError('single-tile ordering')
            savings[serial-pipeline] += 1
            rows.append(row)
        print(layout,'serial minus pipeline',sorted(savings.items()))
        data[layout] = [list(plans.values()),rows]
    return json.dumps(data,separators=(',',':'))


if __name__=='__main__':
    data = generate()
    path = demo.ROOT/'bank-timing.html'
    start,end = '<script id="cases" type="application/json">','</script>'
    before,rest = path.read_text().split(start)
    current,after = rest.split(end,1)
    if sys.argv[1:]==['--write']:
        path.write_text(before+start+data+end+after)
    elif sys.argv[1:] or current!=data:
        raise SystemExit('timing records differ, regenerate with --write')
