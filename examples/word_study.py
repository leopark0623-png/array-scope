"""Check both write schedules on every live eight-clock read mask."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

from scale_study import workload

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from verify import recycle, residency
from verify.edges import require


def outputs(binary):
    source,c = workload(8,16,1)
    yield 'word-vector.txt',source
    rows = [list(map(int,row.split())) for row in source.splitlines()[1:]]
    job = rows[:8],rows[8:]
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow('mask ready buffered aligned buffered_wait aligned_wait winner'.split())
    for mask in range(1,256):
        ready = f'{mask:08b}'
        cycles,waits = [],[]
        for align in (0,1):
            args = (f'--resume 1 --order snake --size 8 --bandwidth 5 --banks 8 --split-words 1 '
                    f'--align-reads {align} --copy-width 3 --recycle 1 --copy-order idle '
                    f'--read-ready {ready} --inspect 1 --tap 1 --trace 1')
            run = json.loads(subprocess.check_output([binary,*args.split()],input=source.encode()))
            require(run['c']==c,'wrong signed result')
            require(not residency.check(run,[job])['mismatches'],'wrong cell state')
            recycle.check(run)
            stats = run['stats']
            require((stats['read_bytes'],stats['write_bytes'])==(144,32),'traffic mismatch')
            require(run['split']['loads']==(0 if align else 13),'fragment count')
            require(stats['cycles']==(66 if align else 73)+stats['blocked'],'cycle accounting')
            cycles.append(stats['cycles'])
            waits.append(stats['blocked'])
        x,y = cycles
        table.writerow([ready,ready.count('1'),x,y,*waits,
                        'buffered' if x<y else 'aligned' if x>y else 'tie'])
    yield 'words.csv',out.getvalue()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    opts = parser.parse_args()
    for name,data in outputs(ROOT/'build/arrayscope'):
        if opts.check:
            require((HERE/name).read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            (HERE/name).write_bytes(data.encode())
