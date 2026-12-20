"""Replay worst-case witnesses for a six-tile, 84-byte logical store."""
import argparse
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from bounds import Scheduler, bound, suffix
from storage import frontier


def verify(binary,job,exhaustive=False):
    words = iter(map(int,job.split()))
    m,k,n = next(words),next(words),next(words)
    a = [[next(words) for _ in range(k)] for _ in range(m)]
    b = [[next(words) for _ in range(n)] for _ in range(k)]
    expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    if (m,k,n)!=(5,7,10):
        raise ValueError('unexpected example shape')
    limits = (2,1,56)
    full = Scheduler(m,k,n,size=4,bandwidth=8,cache=3,stage=28)
    result = frontier(full,84,*limits)

    def replay(slots,stage,path,point):
        args = [binary,'--resume','1','--delays','1','--cache',str(slots),
                '--stage',str(stage),'--size','4','--bandwidth','8',
                '--path',','.join(map(str,path))]
        data = json.loads(subprocess.check_output(args,text=True,input=job+suffix(point)))
        stats = data['stats']
        if (data['c']!=expected or stats['cycles']!=point['maximum'] or
                stats['blocked']!=point['blocked'] or stats['peak_bytes']>stage):
            raise ValueError((slots,stage,path,'invalid witness'))
        return slots*28+stage,stats['read_bytes'],stats['cycles']

    selected = set()
    for point in result['frontier']:
        key = replay(point['slots'],point['stage'],point['path'],point)
        if key!=(point['allocated'],point['read_bytes'],point['maximum']):
            raise ValueError('incorrect metrics')
        selected.add(key)
    if exhaustive:
        cloud = set()
        for slots in (2,3):
            for stage in range(85-28*slots):
                model = Scheduler(m,k,n,size=4,bandwidth=8,cache=slots,stage=stage)
                for path in permutations(range(6)):
                    point = bound(model,path,*limits)
                    cloud.add(replay(slots,stage,path,point))
        if not selected<=cloud or any(not any(all(x<=y for x,y in zip(p,q))
                                              for p in selected) for q in cloud):
            raise ValueError('missing nondominated point')
    return sorted(selected)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all',action='store_true',help='run all 21600 byte/order witnesses')
    opts = parser.parse_args()
    points = verify(ROOT/'build/arrayscope',(ROOT/'examples/5x7x10.txt').read_text(),opts.all)
    print('allocated_bytes,read_bytes,worst_clocks')
    for point in points:
        print(*point,sep=',')
