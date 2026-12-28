"""Diagnose one write incident OR one flipped recorder bit per capture."""
import argparse
from functools import reduce
from itertools import combinations
import json
from operator import xor
from pathlib import Path

from .local_write import LABEL, active, validate

# Repeated labels occur only in non-overlapping windows.
ORDER = sorted(range(16), key=lambda z: z//4 + z%4)
PLAN = (9, 18, 68, 160, 3, 5, 34, 80, 136, 192, 14, 49)
WIRING = {
    5: LABEL,
    6: tuple(x | ((x.bit_count() % 2) << 5) for x in LABEL),
    8: tuple(PLAN[ORDER.index(z) % len(PLAN)] for z in range(16)),
}


def baseline(control, width):
    if type(width) is not int or width not in WIRING:
        raise ValueError('width must be 5, 6 or 8')
    validate(control)
    labels = WIRING[width]
    data = bytearray([0])
    step = 0
    for go in control:
        delta = 0
        if go == '1':
            delta = reduce(xor, (labels[i] for i in active(step)), 0)
            step += 1
        data.append(data[-1] ^ delta)
    return bytes(data)


def diagnose(control, width, data):
    clean = baseline(control, width)
    if (not isinstance(data, (bytes, bytearray)) or len(data) != len(clean)
            or any(x >= 1 << width for x in data)):
        raise ValueError('need one byte per edge including reset, with unused bits clear')
    clocks = [t for t,x in enumerate(data) if x != clean[t]]
    result = dict(status='unexplained' if clocks else 'match', clocks=clocks, causes=[])
    if len(clocks) != 1:
        return result
    t = clocks[0]
    delta = data[t] ^ clean[t]
    result.update(delta=delta, observed=data[t], expected=clean[t])
    causes = result['causes']
    if delta.bit_count() == 1:
        causes.append(dict(kind='recorder', bit=delta.bit_length()-1))
    if t and control[t-1] == '1':
        step = control[:t].count('1')-1
        labels = WIRING[width]
        for n in (1, 2):
            for cells in combinations(active(step), n):
                if reduce(xor, (labels[z] for z in cells)) == delta:
                    causes.append(dict(kind='write', cells=[list(divmod(z,4)) for z in cells]))
    if causes:
        result['status'] = 'unique' if len(causes)==1 else 'ambiguous'
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('control')
    parser.add_argument('capture', type=Path)
    parser.add_argument('--width', type=int, choices=WIRING, default=8)
    args = parser.parse_args()
    try:
        with args.capture.open('rb') as f:
            result = diagnose(args.control, args.width, f.read(258))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result))
    return int(result['status'] != 'match')


if __name__ == '__main__':
    raise SystemExit(main())
