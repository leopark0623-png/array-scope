"""Check proposed lifetimes with the independent reset/READY game."""
from functools import lru_cache
import subprocess

from .edges import require
from .guarantee import game


@lru_cache(maxsize=4096)
def certify(contract, result):
    gap, a, b, stalls, resets = contract
    ab, ba, best = result
    require(best==min(ab,ba), 'wrong order minimum')
    for i, h in enumerate(result):
        require(type(h) is int and h>=max(a,b), 'invalid lifetime')
        # The simulator supports 64 clocks. Out-of-range values only
        # certify infeasibility at that limit, not the exact excess.
        for bound in {min(h,64),min(h-1,64)}:
            if bound>=max(a,b):
                won = game(gap,bound,a,b,stalls,resets)[i]
                require(won==(h<=bound), 'admission boundary mismatch')
    return best


def size(binary, contracts):
    rows = list(contracts)
    for row in rows:
        require(len(row)==5 and all(type(x) is int for x in row), 'bad sizing input')
    data = ''.join(' '.join(map(str,row))+'\n' for row in rows)
    lines = subprocess.check_output([binary],input=data,text=True,timeout=60).splitlines()
    return [certify(tuple(row),tuple(map(int,line.split())))
            for row,line in zip(rows,lines,strict=True)]
