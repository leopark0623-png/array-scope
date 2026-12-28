"""Check a nine-bit MAC event recording against a requested packed schedule."""
import argparse
import json
from pathlib import Path
import re
import sys

from . import edges, replay
from .edges import require


def active(side, h, w, k, advance):
    """Return physical cell index -> term on a one-based advance."""
    return {r*side+c:advance-r-c-1 for r in range(h) for c in range(w)
            if 1 <= advance-r-c <= k}


def signature(indices):
    result = 0
    for index in indices:
        result ^= 256 | index
    return result


def explain(side, expected, observed):
    value = signature(expected)
    difference = value ^ observed
    if not difference:
        return None
    info = dict(expected=value, observed=observed, difference=difference,
                verdict='inconsistent with one missing MAC')
    index = difference & 255
    if difference & 256 and index in expected:
        info.update(verdict='single omission candidate', row=index//side, col=index%side,
                    term=expected[index])
    return info


def compare(case, text):
    clocks = edges.validate(case)
    require(type(text) is str and len(text)<=5*clocks and text.endswith('\n'),
            'expected a line per replay clock, including final LF')
    rows = text.split('\n')[:-1]
    require(len(rows)==clocks, 'capture length mismatch')
    first = None
    t = mismatches = 0
    for epoch, tile in enumerate(case['epochs']):
        h,k,w = len(tile['a']),len(tile['b']),len(tile['b'][0])
        step = 0
        for action in 'R'+tile['enable']:
            require(re.fullmatch(r'[01][0-9a-f]{2}\r?',rows[t]), f'invalid sample at clock {t}')
            step += action=='1'
            expected = active(case['size'],h,w,k,step) if action=='1' else {}
            issue = explain(case['size'],expected,int(rows[t],16))
            if issue:
                mismatches += 1
                if first is None:
                    first = dict(clock=t,epoch=epoch,action=action,advance=step,**issue)
            t += 1
    return dict(clocks=clocks,mismatches=mismatches,first=first)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('size',type=int,choices=range(1,17))
    parser.add_argument('pins',type=Path)
    parser.add_argument('recording',type=Path)
    args = parser.parse_args()
    with args.pins.open('rb') as f:
        case = replay.decode(args.size,f.read(200000*97+8).decode('ascii'))
    with args.recording.open('rb') as f:
        result = compare(case,f.read(5*edges.validate(case)+1).decode('ascii'))
    print(json.dumps(result))
    return int(bool(result['mismatches']))


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,OSError) as error:
        print(error,file=sys.stderr)
        sys.exit(2)
