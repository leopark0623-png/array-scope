"""Check the fixed workloads and regenerate the offline replay."""
from collections import Counter
import json
import sys

from pin_reference import check
from test_stream_pins import demo
from pack_ahead import shared, wide


def pair(case,**args):
    runs = []
    for ahead in (None,1):
        j = case(ahead=ahead,**args)
        run = demo.capture(**j)
        check(j,run)
        runs.append(run)
    # A cut may cancel one run after the other has already committed.
    # Compare each independently in that case, including discarded stores.
    if args.get('cut',999)!=999:
        return runs
    a,b = runs
    if a['c']!=b['c'] or [s[1:] for s in a['stores']]!=[s[1:] for s in b['stores']]:
        raise AssertionError('numerical divergence')
    if [s[1:] for s in a['bank_reads']]!=[s[1:] for s in b['bank_reads']]:
        raise AssertionError('reordered or repeated reads')
    return runs


def events(run):
    inputs,outputs,conflicts = [],[],[]
    for e in run['trace']:
        t = e['cycle']
        inp = e.get('input',e)
        if inp.get('contended'):
            conflicts.append(t)
        if inp['panel'] in ('A','B') and inp['ready']:
            inputs.append(t)
        if e['panel']=='C' and e['ready']:
            outputs.append(t)
    return [len(run['trace']),inputs,outputs,conflicts]


def generate():
    data = {}
    for bus in ('priority','parallel'):
        rows = []
        hist = Counter()
        for phase in range(7):
            for n in range(1,32):
                both = pair(shared,mask=format(n,'05b'),phase=phase,bus=bus)
                row = [events(run) for run in both]
                hist[row[0][0]-row[1][0]] += 1
                rows.append(row)
        print(bus,sorted(hist.items()),'wins/ties/losses',
              sum(v for k,v in hist.items() if k>0),hist[0],sum(v for k,v in hist.items() if k<0))
        data[bus] = rows
    hist = Counter()
    for n in range(1,128):
        a,b = pair(wide,mask=format(n,'07b'))
        hist[len(a['trace'])-len(b['trace'])] += 1
    print('wide',sorted(hist.items()))
    return json.dumps(data,separators=(',',':'))


if __name__=='__main__':
    value = generate()
    path = demo.ROOT/'pack-ahead.html'
    start,end = '<script id="cases" type="application/json">','</script>'
    before,rest = path.read_text().split(start)
    current,after = rest.split(end,1)
    if sys.argv[1:]==['--write']:
        path.write_text(before+start+value+end+after)
    elif sys.argv[1:] or current!=value:
        raise SystemExit('lookahead records differ, regenerate with --write')
