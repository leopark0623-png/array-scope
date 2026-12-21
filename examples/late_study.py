"""Replay all three policies against identical reset and service schedules."""
import argparse
import csv
import io
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from verify import late
from verify.edges import require


def scenario(bits,first,second,mask,cut=3,delay=2):
    return 1,bits,mask,[(-1,first,[[2]],[[3]]),(1,second,[[-1]],[[7]]),(cut,delay,[[5]],[[7]])]


def outputs(binary):
    yield 'tag-wrap.txt',late.encode(*scenario(1,5,4,'1',2,4))
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    fields = ('finish','quiet','peak','waits','dropped')
    table.writerow(['first','second','mask']+[f'{name}_{field}' for name in
                   ('drain','one','two') for field in fields])
    for first,second,m in product(range(1,9),range(1,9),range(1,16)):
        mask = f'{m:04b}'
        row = [first,second,mask]
        for bits in range(3):
            run = late.simulate(scenario(bits,first,second,mask),binary)
            require(run['c']==[[35]] and run['peak']<=1<<bits,'bad product or occupancy')
            row.extend(run[f] for f in fields)
        table.writerow(row)
    yield 'late.csv',out.getvalue()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    opts = parser.parse_args()
    for name,data in outputs(ROOT/'build/late'):
        if opts.check:
            require((HERE/name).read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            (HERE/name).write_bytes(data.encode())
