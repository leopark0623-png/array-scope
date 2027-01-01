"""Rebuild the launch grids from the C++ pin executable."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'examples'))
from phase_risk import solve

def examples():
    cases = []
    for a,b,guarded in [('110010000101','001001101100',False),
                        ('110010000101','001001101100',True),
                        ('1010000','1000100',False),('001','01001',False)]:
        r = solve(a,b,guarded=guarded,complete=True)
        fast = solve(a,b,guarded=guarded)
        if (r.shifts,r.worst) != (fast.shifts,fast.worst):
            raise ValueError('pruning changed the optimum')
        cases.append(dict(read=a,write=b,guarded=guarded,bounds=r.bounds,
                          grid=r.grid,calls=r.calls,fast=fast.calls))
    return json.dumps(cases,separators=(',',':'))


if __name__ == '__main__':
    page = ROOT/'phase-risk.html'
    prefix,rest = page.read_text().split('<script id="runs" type="application/json">')
    old,tail = rest.split('</script>',1)
    data = examples()
    if sys.argv[1:] == ['--write']:
        page.write_text(prefix+'<script id="runs" type="application/json">'+data+'</script>'+tail)
    elif data != old:
        raise SystemExit('stale launch grids')
    print('Four launch grids checked')
