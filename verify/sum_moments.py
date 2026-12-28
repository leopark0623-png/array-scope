"""Check two signed post-edge accumulator moments against packed inputs."""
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


# -1073741824 -68719476736 plus CRLF
MAX_LINE = 26
SAMPLE = re.compile(r'(0|-?[1-9][0-9]{0,9}) (0|-?[1-9][0-9]{0,10})\r?')


def compare(case, text):
    clocks = edges.validate(case)
    require(type(text) is str and len(text) <= MAX_LINE*clocks and text.endswith('\n'),
            'expected a line per clock with final LF')
    rows = text.split('\n')[:-1]
    require(len(rows) == clocks, 'capture length mismatch')
    mismatches = 0
    first = None
    for t,(epoch, action, step, frame) in enumerate(edges.expected(case)):
        match = SAMPLE.fullmatch(rows[t])
        require(match, f'invalid sample at clock {t}')
        total, weighted = map(int, match.groups())
        require(-2**30 <= total < 2**30 and -2**36 <= weighted < 2**36,
                f'out of range at clock {t}')
        expected = [sum(pe[4] for pe in frame), sum(i*pe[4] for i,pe in enumerate(frame))]
        observed = [total, weighted]
        if expected != observed:
            mismatches += 1
            # Later differences can be the same error persisting in a register.
            if first is None:
                issue = explain(case['size'], case['epochs'][epoch], action, step,
                                expected, observed)
                first = dict(clock=t, epoch=epoch, action=action, advance=step, **issue)
    return dict(clocks=clocks, mismatches=mismatches, first=first)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('size', type=int, choices=range(1,17))
    parser.add_argument('pins', type=Path)
    parser.add_argument('recording', type=Path)
    args = parser.parse_args()
    with args.pins.open('rb') as f:
        case = replay.decode(args.size, f.read(200000*97+8).decode('ascii'))
    with args.recording.open('rb') as f:
        result = compare(case, f.read(MAX_LINE*edges.validate(case)+1).decode('ascii'))
    print(json.dumps(result))
    return int(bool(result['mismatches']))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        sys.exit(2)
