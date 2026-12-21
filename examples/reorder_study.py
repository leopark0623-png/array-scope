"""Exhaust all seven binary delays and three-bit service phases for one tile."""
import argparse
import csv
import io
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from verify import reorder
from verify.edges import require

A = [[2,3,4,5,6,7],[-3,5,0,9,1,-2]]
B = [[4,5],[2,-4],[3,1],[-1,3],[9,-7],[2,8]]


def single(ready,pattern):
    return 2,0,ready,[(-1,pattern,A,B)]


def compact(run):
    return dict(clocks=run['finish']+1,gaps=run['gap_clocks'],result=run['c'],
                rows=[[e['issue'],e['offer'],e['action'],e['retire'],e['advance'],
                       e['gap'],e['guard'],e['ring'],e['cells'][0][-1]] for e in run['trace']])


def outputs(binary):
    stream = io.StringIO()
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow(['mask','diagonal_delays','cycles_1','cycles_2','cycles_3','cycles_4',
                     'gaps_1','gaps_2','gaps_3','gaps_4'])
    for mask in range(1,8):
        ready = f'{mask:03b}'
        for pattern in product((1,6),repeat=7):
            case = single(ready,pattern)
            runs = [reorder.simulate(case,d,'1',binary) for d in range(1,5)]
            require(all(r['c']==[[89,31],[-6,-31]] for r in runs),'result changed')
            writer.writerow(['m'+ready,' '.join(map(str,pattern)),*[r['finish']+1 for r in runs],
                             *[r['gap_clocks'] for r in runs]])
    yield 'reorder.csv',stream.getvalue()
    wrap = 1,0,'1',[(-1,[3,5],[[2,3]],[[4],[5]]),(2,[2],[[7,-8]],[[-2],[6]])]
    presets = [('contention',single('001',[1,1,6,1,1,1,6]),'1'),
               ('stream',single('111',[6]),'1'),
               ('blocked',single('1',[6,1,1,1]),'00000001'),
               ('reuse',wrap,'1')]
    data = {}
    for name,case,consume in presets:
        yield 'reorder-'+name+'.txt',reorder.encode(case)
        data[name] = dict(ready=case[2],consume=consume,delays=[job[1] for job in case[3]],
                          runs=[compact(reorder.simulate(case,d,consume,binary)) for d in range(1,5)])
    page = (ROOT/'reorder.html').read_text()
    marker = '<script type="application/json" id="captures">'
    start = page.index(marker)+len(marker)
    yield '../reorder.html',page[:start]+json.dumps(data,separators=(',',':'))+page[page.index('</script>',start):]


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    for name,data in outputs(ROOT/'build/late'):
        if args.check:
            require((HERE/name).read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            (HERE/name).write_bytes(data.encode())
