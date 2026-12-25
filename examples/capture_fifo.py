"""Replay checked C++ installation edges through a separate trace port."""
import argparse
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.payload import control, scan_inputs
from verify.capture_fifo import BINARY, batch, line
from verify.dropout import REDUNDANT, diagnose
from verify.diagnose import require

MASKS = ('1111000'*4, '1'*16+'0'*12)


def source():
    job,_ = control(*scan_inputs(REDUNDANT))
    records = [(r[0],r[8:]) for r in job['descriptor_state'] if job['events'][r[0]][0]=='I']
    require(job['cycles']==61 and job['c']==[72] and
            records==[(5+7*i,list(row)) for i,row in enumerate((*REDUNDANT,(1,1,1,1)))],
            'unexpected installation trace')
    return job['cycles'],records


def sweep(binary, write):
    cycles, records = source()
    fixtures = {}
    dimensions = list(product(range(2),('raw','packed'),('drop','hold'),range(1,4),range(28)))
    cases = []
    for mode, fmt, policy, depth, offset in dimensions:
        mask = MASKS[mode]
        cases.append((cycles, records, depth, fmt, policy, mask[offset:]+mask[:offset]))
    for key, case, (result,rows) in zip(dimensions,cases,batch(cases,binary),strict=True):
        mode, fmt, policy, depth, offset = key
        lost = [i+1 for i,(_,ok) in enumerate(result['decisions']) if not ok]
        if policy == 'hold':
            require(not lost, 'held record lost')
        else:
            require(result['producer']==cycles, 'unexpected producer stall')
        # The terminal marker uses the same FIFO and can itself be lost.
        if 8 not in lost:
            require(rows.pop()==[1,1,1,1], 'bad sentinel')
        if len(rows)>=6:
            missing, matches = diagnose(rows)
            require(matches==[('match',)] and [j for j in lost if j!=8]==
                    ([] if missing is None else [missing]), 'diagnosis disagreement')
        group = f'{mode}-{fmt}-{policy}-{depth}'
        fixtures.setdefault(group,[]).append([result['producer'],result['total'],result['peak'],lost])
    for mode,fmt in product(range(2),('raw','packed')):
        for d in (1,2,3):
            drop = fixtures[f'{mode}-{fmt}-drop-{d}']
            hold = fixtures[f'{mode}-{fmt}-hold-{d}']
            print(mode,fmt,d,'max lost',max(len(r[3]) for r in drop),
                  'max hold',max(r[0]-cycles for r in hold),'phase zero',drop[0],hold[0])
            require(all((not a[3])==(b[0]==cycles) for a,b in zip(drop,hold)),
                    'first overflow differs')
    print(len(cases),'replays verified')
    text = 'const captureData = '+json.dumps(fixtures,separators=(',',':'))+';\n'
    for name, content in [('capture-data.js',text), ('capture.txt',line((cycles,records,2,'raw','hold',MASKS[1]))+'\n')]:
        path = ROOT/'examples'/name
        if write:
            path.write_text(content)
        require(path.read_text()==content,'stale '+name)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary',type=Path,default=BINARY)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    sweep(args.binary,args.write)
