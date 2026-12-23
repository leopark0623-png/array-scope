"""Cross-check inferred lane coordinates against signed C++ response bytes."""
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.shape_study import BASE, LAYOUTS, capture
from verify.edges import require
from verify.witness import origins, parse


def cases():
    rng = random.Random(83)
    modes = [(False,'direct'),(True,'direct'),(True,'serial'),(True,'overlap')]
    for shape in product(range(1,7),range(2,33),range(1,7)):
        for skew in LAYOUTS:
            oldest,mode = rng.choice(modes)
            yield replace(BASE,shape=shape,skew=skew,first=3,second=10,mask='1011',
                          stalls=1,delay=rng.randint(2,64),oldest=oldest,timing=mode,
                          width=rng.randint(1,4),depth=rng.randint(1,4))


def value(cell,g):
    i,j = cell['row'],cell['col']
    if cell['matrix']=='A':
        return (53*i+37*j+g)%256-128
    return 127-(61*j+19*i+g)%256


def audit(c,lines,counts):
    history = {}
    require(parse(c.line())==c,'stimulus round trip')
    for line,(t,g,owner) in zip(lines,origins(c,lines),strict=True):
        op,*fields = line.split()
        counts[op] += 1
        if op=='issue':
            require(t==owner['issued'] and g==owner['job'],'issue stamp')
            history[t] = owner
            if owner['previous_id'] is not None:
                counts['reused'] += 1
        elif owner:
            require(history[owner['issued']]==owner,'lost issue')
            if op in ('take','drop','hold','old','discard','hold-copy'):
                values = [value(cell,owner['job']) for cell in owner['lanes']]
                require(values==list(map(int,fields[4::2])),'wrong source byte')
                counts['lane_samples'] += len(values)


def sweep(binary):
    counts = Counter()
    for c,t,_,lines in capture(binary,cases()):
        if t is None:
            require(lines[-1]=='unproven','unexpected rejection')
            counts['unproven'] += 1
        else:
            audit(c,lines,counts)
    require(counts['end']+counts['unproven']==5580,'incomplete panel')
    for name in ('end','unproven','issue','reused','lane_samples'):
        print(name,counts[name])


if __name__=='__main__':
    sweep(ROOT/'build/watch')
