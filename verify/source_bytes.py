"""Locate stable response corruption shared by both capture channels."""
import argparse
import json
from pathlib import Path

from .edges import require
from .hold import HELD, READY
from .ingress import crosscheck, decode
from .watch import predict
from .witness import origins, parse


def operand(c, job, matrix, i, j):
    """Read row-major inputs without consulting the predictor's response bytes."""
    m, k, n = c.shape
    if c.data:
        index = i*k+j if matrix == 'A' else m*k+i*n+j
        return c.data[job][index]
    if matrix == 'A':
        return (53*i+37*j+job) % 256 - 128
    return 127 - (19*i+61*j+job) % 256


def products(c, values):
    """Rebuild each final dot product from the reads for its own tile."""
    m, k, n = c.shape
    results, changes, terms = [], [], []
    for i in range(m):
        for j in range(n):
            tile = (i-i%2, j-j%2)
            expected = received = 0
            for q in range(k):
                a, b = operand(c, 2, 'A', i, q), operand(c, 2, 'B', q, j)
                x, y = values[tile, 'A', i, q], values[tile, 'B', q, j]
                if a != x or b != y:
                    terms.append(dict(row=i, col=j, q=q, expected=[a,b], received=[x,y],
                                      delta=x*y-a*b))
                expected += a*b
                received += x*y
            if received != expected:
                changes.append(dict(row=i, col=j, expected=expected, received=received))
            results.append(received)
    return results, changes, terms


def audit(c, raw, events, *, packed=False, slow_read=None):
    """Require a complete, protocol-correct shaped trace. Isolate data failures."""
    raw, events = list(raw), list(events)
    require(c.shape and c.second_delay, 'expected shaped paired replay')
    edges = crosscheck(c, raw, events)
    samples = decode(raw)
    ref = list(predict(c, packed=packed, slow_read=slow_read))
    require(ref[-1].startswith('end ') and len(events) == len(ref), 'incomplete schedule')
    commit = int(ref[-1].split()[1])
    values, faults = {}, []
    for expected, got, (t, _, owner) in zip(ref, events, origins(c, ref, packed=packed), strict=True):
        fields = expected.split()
        op = fields[0]
        if op == 'end':
            require(got.split()[:2] == fields[:2], 'publication clock')
            continue
        if op not in HELD and op not in READY:
            require(got == expected, f'control mismatch at edge {t}')
            continue
        # Ignore only the interleaved data bytes. Use reference ownership
        # even when the same wire ID served an earlier, interrupted job.
        actual = got.split()
        require(actual[:4] == fields[:4] and actual[4::2] == fields[4::2],
                f'response route at edge {t}')
        g = owner['job']
        tile = tuple(owner['tile'])
        for cell in owner['lanes']:
            lane, matrix = cell['lane'], cell['matrix']
            i, j = cell['row'], cell['col']
            want = operand(c, g, matrix, i, j)
            seen = samples[t].data[lane]
            if seen != want:
                faults.append(dict(edge=t, issued=owner['issued'], job=g, event=op,
                                   tail=t>=commit, lane=lane, matrix=matrix, row=i, col=j,
                                   tile=list(tile), expected=want, observed=seen))
            if g == 2 and op == 'take':
                key = tile, matrix, i, j
                require(key not in values, f'repeated tile input at edge {t}')
                values[key] = seen
    results, changes, terms = products(c, values)
    reported = list(map(int, events[-1].split()[2:]))
    require(results == reported, 'published matrix inconsistent with received operands')
    return dict(edges=edges, publication=commit, first=faults[0] if faults else None,
                wrong_samples=len(faults), samples=faults, terms=terms,
                changes=changes, product=reported)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('witness', type=Path)
    parser.add_argument('--case', help='select a stored capture from a study file')
    parser.add_argument('raw', type=Path, nargs='?')
    parser.add_argument('events', type=Path, nargs='?')
    parser.add_argument('--slow-read', type=int, help='zero-based slow source read in each job')
    parser.add_argument('--packed', action='store_true', help='parity on the data link')
    args = parser.parse_args()
    try:
        doc = json.loads(args.witness.read_text())
        if args.case:
            require(not args.raw and not args.events, 'unexpected trace files')
            case = doc[args.case]
            report = audit(parse(case['stimulus']), case['raw'], case['events'], packed=args.packed, slow_read=args.slow_read)
        else:
            require(args.raw and args.events, 'supply both raw CSV and event log')
            report = audit(parse(doc['stimulus']), args.raw.read_text().splitlines(),
                           args.events.read_text().splitlines(), packed=args.packed, slow_read=args.slow_read)
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    return int(report['first'] is not None)


if __name__ == '__main__':
    raise SystemExit(main())
