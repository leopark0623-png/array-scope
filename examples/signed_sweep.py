"""Cover every signed byte pair at the mesh output with a zero guard term."""
from dataclasses import replace
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.shape_study import BASE, capture, measure
from verify.edges import require


def groups():
    # K=5 exercises bank splits. The same nonzero term index must be
    # used across all lanes in a case, so no other term can contribute.
    chunks = [range(i,min(i+6,128)) for i in range(-128,128,6)]
    for i,(xs,ys) in enumerate(product(chunks,repeat=2)):
        q = i%5
        a = tuple(x if p==q else 0 for x in xs for p in range(5))
        b = tuple(y if p==q else 0 for p in range(5) for y in ys)
        block = a+b
        yield xs,ys,replace(BASE,shape=(len(xs),5,len(ys)),data=(block,)*3)


def sweep(binary):
    seen = set()
    batches = 0
    jobs = (replace(c,skew=s) for _,_,c in groups() for s in (0,'auto'))
    runs = iter(capture(binary,jobs))
    for xs,ys,base in groups():
        pairs = list(product(xs,ys))
        require(seen.isdisjoint(pairs),'repeated pair')
        seen.update(pairs)
        for s in (0,'auto'):
            c,t,_,lines = next(runs)
            require(c==replace(base,skew=s) and t is not None,'case mismatch')
            actual = list(map(int,lines[-1].split()[2:]))
            require(actual==[x*y for x,y in pairs],'signed product mismatch')
            measure(c,t,lines)
            batches += 1
    require(next(runs,None) is None and len(seen)==256**2,'incomplete signed sweep')
    print(f'Checked {len(seen)} distinct signed pairs per layout in {batches} captures')


if __name__=='__main__':
    sweep(ROOT/'build/watch')
