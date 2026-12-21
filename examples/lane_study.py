"""Rebuild the offline bank timing explorer from inspected C++ executions."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from scale_study import workload
from verify import residency, recycle
from verify.edges import require


def outputs(binary):
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow('m k n skew_a skew_b cycles waits peak_rounds reads prefetched input_bytes samples'.split())
    cases = []
    read,write = [''.join('0' if i in slots else '1' for i in range(62))
                  for slots in ((1,56),(16,19))]
    for k,n in [(9,24),(16,24),(9,21)]:
        m = 24
        source,c = workload(m,k,n)
        rows = [list(map(int,line.split())) for line in source.splitlines()[1:]]
        a,b = rows[:m],rows[m:]
        name = f'scale-{m}x{k}x{n}.txt'
        if k==16:
            require((HERE/name).read_text() == source,'scale fixture differs')
        else:
            yield name, source
        for sa,sb in [(0,0),(1,0),(1,1),(0,1)]:
            args = (f'--resume 1 --order snake --cache 2 --recycle 1 --copy-width 2 --copy-order idle '
                    f'--size 8 --bandwidth 2 --stage 20 --banks 8 --skew-a {sa} --skew-b {sb} '
                    f'--read-ready {read} --write-ready {write} --trace 1 --tap 1 --inspect 1')
            run = json.loads(subprocess.check_output([binary,*args.split()],input=source.encode()))
            require(c == run['c'],'incorrect result')
            report = residency.check(run,[(a,b)])
            require(not report['mismatches'],'incorrect PE state')
            recycle.check(run)
            info,stats = run['banking'],run['stats']
            capacity = 2*info['slot_bytes']+20+info['lane_bytes']
            table.writerow([m,k,n,sa,sb,stats['cycles'],info['waits'],info['rounds_max'],
                            info['reads'],stats['prefetched'],capacity,report['samples']])
            tile = 2 if n==21 else 0
            steps = []
            for e in run['trace']:
                if e['tile']==tile and e['phase'] in ('mac','stall'):
                    if e['step']==len(steps):
                        steps.append([e['cycle']])
                    steps[-1].append(e.get('grants',[]))
            cases.append(dict(k=k,n=n,a=sa,b=sb,tile=tile,cycles=stats['cycles'],
                              waits=info['waits'],capacity=capacity,steps=steps))
    yield 'lanes.csv',out.getvalue()
    page = (ROOT/'lanes.html').read_text()
    marker = '<script id="cases" type="application/json">'
    start = page.index(marker)+len(marker)
    end = page.index('</script>',start)
    yield '../lanes.html',page[:start]+json.dumps(cases,separators=(',',':'))+page[end:]


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    options = parser.parse_args()
    for name,data in outputs(ROOT/'build/arrayscope'):
        if options.check:
            require((HERE/name).read_bytes()==data.encode(), name+' differs')
            print('Verified',name)
        else:
            (HERE/name).write_bytes(data.encode())
