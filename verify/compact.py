"""Compare four packed accumulator residues against independent dot products."""
import argparse
import json
from pathlib import Path
import re
import sys

from . import edges, replay
from .edges import require
from .mac_events import active

P = 257


def unpack(word):
    require(0 <= word < 1 << 36, 'not a 36-bit word')
    fields = tuple((word >> shift) & 511 for shift in range(0,36,9))
    require(max(fields) < P, 'unused residue code')
    return fields


def signature(values):
    return tuple(sum(x * i**d for i,x in enumerate(values)) % P for d in range(4))


def difference(expected, recorded):
    return tuple((a-b) % P for a,b in zip(expected,recorded))


def contributions(products):
    return {i:tuple(x*i**d % P for d in range(4)) for i,x in products.items() if x}


def locate(terms, delta):
    """The first two fields identify any nonzero single contribution."""
    previous = {}
    for i,term in terms.items():
        if term == delta:
            return [i]
        a,b,c,d = term
        needed = ((delta[0]-a)%P, (delta[1]-b)%P, (delta[2]-c)%P, (delta[3]-d)%P)
        if needed in previous:
            return [previous[needed],i]
        previous[term] = i
    return []


def compare(case, text):
    clocks = edges.validate(case)
    require(type(text) is str and len(text)<=11*clocks and text.endswith('\n'),
            'expected one word per clock and final LF')
    rows = text.split('\n')[:-1]
    require(len(rows)==clocks, 'wrong capture length')
    side = case['size']
    first = None
    mismatches = 0
    for t,(epoch,action,step,frame) in enumerate(edges.expected(case)):
        require(re.fullmatch(r'[0-9a-f]{9}\r?',rows[t]), f'invalid sample at clock {t}')
        observed = unpack(int(rows[t],16))
        expected = signature([pe[4] for pe in frame])
        if expected == observed:
            continue
        mismatches += 1
        if first is not None:
            continue
        delta = difference(expected,observed)
        candidate = []
        if action=='1':
            tile = case['epochs'][epoch]
            a,b = tile['a'],tile['b']
            terms = active(side,len(a),len(b[0]),len(b),step)
            products = {i:a[i//side][q]*b[q][i%side] for i,q in terms.items()}
            for i in locate(contributions(products),delta):
                candidate.append(dict(row=i//side,col=i%side,term=terms[i],product=products[i]))
        first = dict(clock=t,epoch=epoch,action=action,advance=step,expected=expected,
                     observed=observed,residual=delta,candidate=candidate,
                     verdict='no addition scheduled' if action!='1' else
                     'no single or pair fits' if not candidate else
                     'candidate under the one-or-two nonzero omission model')
    return dict(clocks=clocks,mismatches=mismatches,first=first)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('size',type=int,choices=range(1,17))
    parser.add_argument('pins',type=Path)
    parser.add_argument('capture',type=Path)
    args = parser.parse_args()
    with args.pins.open('rb') as f:
        case = replay.decode(args.size,f.read(200000*97+8).decode('ascii'))
    with args.capture.open('rb') as f:
        result = compare(case,f.read(11*edges.validate(case)+1).decode('ascii'))
    print(json.dumps(result))
    return int(bool(result['mismatches']))


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,OSError) as error:
        print(error,file=sys.stderr)
        sys.exit(2)
