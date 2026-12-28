"""Check signed post-edge accumulator moments against packed inputs."""
import argparse
import json
from pathlib import Path
import re
import sys

from . import edges, replay
from .edges import require
from .mac_events import active


def explain(side, tile, action, step, expected, observed):
    delta, moment = (x-y for x,y in zip(expected, observed))
    if delta == moment == 0:
        return None
    issue = dict(expected=expected, observed=observed, residual=[delta, moment],
                 verdict='inconsistent with one omitted addition')
    if action != '1' or not delta or moment % delta:
        return issue
    index = moment // delta
    a, b = tile['a'], tile['b']
    term = active(side, len(a), len(b[0]), len(b), step).get(index)
    r,c = divmod(index, side)
    if term is not None and a[r][term]*b[term][c] == delta:
        issue.update(row=r, col=c, term=term, verdict='single omission candidate')
    return issue


def signatures(products, squared):
    """Map active nonzero products to their contributions, indexed by physical PE."""
    result = {}
    for i,x in products.items():
        if x:
            result[i] = (x,i*x,i*i*x) if squared else (x,i*x)
    return result


def candidates(terms, residual):
    """Find every single and distinct pair by looking up the missing complement."""
    seen = {}
    found = []
    for i,term in terms.items():
        if term == residual:
            found.append([i])
        complement = (residual[0]-term[0],residual[1]-term[1])
        if len(residual)==3:
            complement += (residual[2]-term[2],)
        if complement in seen:
            found.append([seen[complement],i])
        # For x != 0, the first two entries (x, i*x) identify i uniquely.
        seen[term] = i
    return found


def diagnose(side, tile, action, step, expected, observed):
    d = tuple(x-y for x,y in zip(expected,observed))
    info = dict(expected=expected, observed=observed, residual=list(d),
                determinant=d[0]*d[2]-d[1]**2, candidates=[])
    if action != '1':
        return dict(info,verdict='no addition scheduled')
    a,b = tile['a'],tile['b']
    terms = active(side,len(a),len(b[0]),len(b),step)
    products = {i:a[i//side][q]*b[q][i%side] for i,q in terms.items()}
    for group in candidates(signatures(products,True),d):
        info['candidates'].append([dict(row=i//side,col=i%side,term=terms[i],
                                        product=products[i]) for i in group])
    n = len(info['candidates'])
    return dict(info,verdict='no one- or two-cell fit' if not n else
                'ambiguous' if n>1 else 'single candidate' if len(info['candidates'][0])==1
                else 'pair candidate')


MAX_LINE = 26
SQUARED_LINE = 42
PAIR = r'(0|-?[1-9][0-9]{0,9}) (0|-?[1-9][0-9]{0,10})'
SAMPLE = re.compile(PAIR + r'\r?')
TRIPLE = re.compile(PAIR + r' (0|-?[1-9][0-9]{0,13})\r?')


def compare(case, text, *, squared=False):
    pattern, width = (TRIPLE,SQUARED_LINE) if squared else (SAMPLE,MAX_LINE)
    clocks = edges.validate(case)
    require(type(text) is str and len(text) <= width*clocks and text.endswith('\n'),
            'expected a line per clock with final LF')
    rows = text.split('\n')[:-1]
    require(len(rows) == clocks, 'capture length mismatch')
    mismatches = 0
    first = None
    for t,(epoch, action, step, frame) in enumerate(edges.expected(case)):
        match = pattern.fullmatch(rows[t])
        require(match, f'invalid sample at clock {t}')
        observed = list(map(int, match.groups()))
        total, weighted = observed[:2]
        require(-2**30 <= total < 2**30 and -2**36 <= weighted < 2**36,
                f'out of range at clock {t}')
        expected = [sum(pe[4] for pe in frame), sum(i*pe[4] for i,pe in enumerate(frame))]
        if squared:
            require(-2**44 <= observed[2] < 2**44, f'out of range at clock {t}')
            expected.append(sum(i*i*pe[4] for i,pe in enumerate(frame)))
        if expected != observed:
            mismatches += 1
            # Later differences can be the same error persisting in a register.
            if first is None:
                decoder = diagnose if squared else explain
                issue = decoder(case['size'], case['epochs'][epoch], action, step,
                                expected, observed)
                first = dict(clock=t, epoch=epoch, action=action, advance=step, **issue)
    return dict(clocks=clocks, mismatches=mismatches, first=first)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('size', type=int, choices=range(1,17))
    parser.add_argument('pins', type=Path)
    parser.add_argument('recording', type=Path)
    parser.add_argument('--squared',action='store_true',
                        help='require a third field and list single or pair candidates')
    args = parser.parse_args()
    with args.pins.open('rb') as f:
        case = replay.decode(args.size, f.read(200000*97+8).decode('ascii'))
    with args.recording.open('rb') as f:
        width = SQUARED_LINE if args.squared else MAX_LINE
        result = compare(case, f.read(width*edges.validate(case)+1).decode('ascii'),
                         squared=args.squared)
    print(json.dumps(result))
    return int(bool(result['mismatches']))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        sys.exit(2)
