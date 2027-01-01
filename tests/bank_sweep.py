"""Rebuild the offline experiment from independently checked C++ traces."""
from collections import Counter
import json
import sys

from pin_reference import check
from test_stream_pins import demo
from output_banks import job, LAYOUTS


def export():
    data = {}
    for cols in (1,2,3):
        for policy in ('reread','reuse'):
            runs = []
            signs = Counter()
            # Identical ordered read plans across masks allow the viewer
            # to reuse slot labels and store just the variable clock times.
            plans = {}
            for i in range(1,128):
                mask = format(i,'07b')
                row = []
                for key,layout in enumerate(LAYOUTS):
                    j = job(cols,mask,policy,layout)
                    r = demo.capture(**j)
                    check(j,r)
                    if layout is None:
                        baseline = r
                    if layout=='stripe' and {k:v for k,v in r.items() if k!='bank_reads'}!=baseline:
                        raise AssertionError('stripe differs from two ports')
                    clocks = [e[0] for e in r['collections']]
                    offers = [[first,t] for t,g,first,tile,x in r['offers'] if r['trace'][t]['ready']]
                    plan = [[e[2:] for e in r['collections']],
                            [e[1:] for e in r.get('bank_reads',[])]]
                    if plans.setdefault(key,plan)!=plan:
                        raise AssertionError('mask-dependent plan')
                    row.append([len(r['trace']),clocks,offers])
                a,b,c,_ = [x[0] for x in row]
                if a>min(b,c):
                    raise AssertionError('unexpected speedup over unrestricted reads')
                signs['linear' if b<c else 'xor' if c<b else 'tie'] += 1
                runs.append(row)
            print(cols,policy,dict(signs))
            data[f'{cols}-{policy}'] = [list(plans.values()),runs]
    return json.dumps(data,separators=(',',':'))


if __name__=='__main__':
    value = export()
    path = demo.ROOT/'output-banks.html'
    start,end = '<script type="application/json" id="data">','</script>'
    text = path.read_text()
    before,rest = text.split(start)
    current,after = rest.split(end,1)
    if sys.argv[1:]==['--write']:
        path.write_text(before+start+value+end+after)
    elif sys.argv[1:] or current!=value:
        raise SystemExit('offline bank data differs, regenerate with --write')
