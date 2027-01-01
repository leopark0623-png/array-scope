"""Embed validated service events for three pairs of clock traces."""
from pathlib import Path
import json
import sys

from fair_sweep import compare, audit, check


def extract(job, run):
    audit(job, run)
    check(job, run)
    rows = []
    for e in run['trace']:
        inp = e.get('input',e)
        def label(p):
            return p['panel']+str(p['target'])+'+'+str(p['offset'])
        read = inp['panel'] in ('A','B')
        write = e['panel']=='C'
        rows.append([e['phase'], label(inp) if read else '', label(e) if write else '',
                     int(read and inp['ready']), int(write and e['ready']), int(inp.get('owed',False))])
    return rows


def data():
    cases = []
    for phase,mask in ((6,'10110'), (0,'01010'), (0,'10110')):
        pair = compare(phase=phase,mask=mask)
        cases.append([pair[0][0]['read'], mask, [extract(j,r) for j,r in pair]])
    return json.dumps(cases,separators=(',',':'))


if __name__ == '__main__':
    path = Path(__file__).resolve().parents[1]/'fair-bus.html'
    marker = '<script id="data" type="application/json">'
    before, rest = path.read_text().split(marker)
    old, after = rest.split('</script>',1)
    value = data()
    if sys.argv[1:] == ['--write']:
        path.write_text(before+marker+value+'</script>'+after)
    elif old != value:
        raise AssertionError('stale bus replay')
