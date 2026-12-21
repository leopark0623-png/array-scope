"""Replay every always-ready-read case with the full C++ mesh."""
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def check(times):
    data = (ROOT/'examples/scale-24x16x24.txt').read_bytes()
    rows = [list(map(int,row.split())) for row in data.splitlines()]
    a,b = rows[1:25],rows[25:]
    expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    runs = 0
    losses = []
    # The first read mask in --times is empty. Consume just this slice.
    with open(times) as stream:
        for count in range(3):
            for pair in combinations(range(64),count):
                mask = ''.join('0' if i in pair else '1' for i in range(64))
                target = list(map(int,next(stream).split()))
                actual = []
                for p,s in ((6,52),(8,16),(8,18),(8,20)):
                    args = [ROOT/'build/arrayscope','--size',str(p),'--cache','2','--resume','1',
                            '--order','snake','--bandwidth','2','--trace','0','--stage',str(s),
                            '--read-ready','1','--write-ready',mask]
                    run = json.loads(subprocess.check_output(args,input=data,timeout=20))
                    if run['c']!=expected:
                        raise ValueError(('wrong matrix',pair,p,s))
                    actual.append(run['stats']['cycles'])
                    runs += 1
                if actual!=target:
                    raise ValueError((pair,actual,target))
                if actual[2]>actual[0]:
                    losses.append(pair)
    print('Full mesh runs',runs,'and write-only losses at 274 B',losses)


if __name__=='__main__':
    check(sys.argv[1])
