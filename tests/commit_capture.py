"""Embed a narrow window of checked C++ pin captures for offline replay."""
import json
from pathlib import Path
import sys

from fair_sweep import check, audit
from fair_bus import capture
from commit_risk import solve, project, replay_job

ROOT = Path(__file__).resolve().parents[1]
A, B, K = '110010000101', '001001101100', '00100000'


def build():
    base = solve(A,B,complete=True)
    r = project(base,K,101)
    runs = []
    for shift,t,reset in [(10,0,None),(10,12,None),(10,12,102),(10,12,103),(11,22,None)]:
        j = replay_job(A,B,K,shift,t)
        if reset is not None:
            j['reset'] = reset
        data = capture(**j)
        check(j,data)
        audit(j,data)
        rows = [[e['cycle'],e['phase'],e['panel'],int(e['valid']),int(e['ready']),
                 e['pending'],e['visible'],e['generation']] for e in data['trace'][93:]]
        if t == r.shifts[shift].launch and reset is None and len(data['trace']) != r.shifts[shift].worst:
            raise ValueError('witness does not attain predicted time')
        runs.append(dict(shift=shift,launch=t,reset=reset,mask=j['commit'],
                         discarded=data['sink']['discarded'],rows=rows))
    return json.dumps(dict(runs=runs,grid=base.grid,mask=K),separators=(',',':'))


if __name__ == '__main__':
    page = ROOT/'commit-risk.html'
    prefix,rest = page.read_text().split('<script id="data" type="application/json">')
    old,tail = rest.split('</script>',1)
    data = build()
    if sys.argv[1:] == ['--write']:
        page.write_text(prefix+'<script id="data" type="application/json">'+data+'</script>'+tail)
    elif old != data:
        raise SystemExit('stale commit replay')
    print('Five capture windows and the base grid checked')
