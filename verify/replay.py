"""Check a packed capture against independent prefix sums and the C++ mesh."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from . import edges
from .edges import require

RECORD = re.compile(r'[01] [01] [1-9][0-9]? [1-9][0-9]?( (0|[1-9a-f][0-9a-f]{0,31})){4}')


def decode(p, source):
    """Find a feasible depth interval from every lane, including absences."""
    require(type(p) is int and 1 <= p <= 16, 'invalid mesh size')
    lines = source.split('\n')
    require(re.fullmatch('[1-9][0-9]{0,5}', lines[0]) and lines[-1] == '' and
            len(lines) == 2+int(lines[0]) and int(lines[0])*p*p <= 200000, 'bad pin count')
    epochs = []
    controls = []

    def finish():
        # At any observed cell both required inputs have already arrived.
        # The missing suffix is immaterial, so use the shortest consistent K.
        epochs.append(dict(a=[row[:lo] for row in west],
                           b=[list(row) for row in zip(*(col[:lo] for col in north))],
                           enable=''.join(controls)))

    for t, line in enumerate(lines[1:-1]):
        error = f'invalid pins at clock {t}'
        require(RECORD.fullmatch(line), error)
        fields = line.split()
        reset, go, h, w = map(int, fields[:4])
        wm, nm, wa, nb = (int(x, 16) for x in fields[4:])
        if reset:
            require(not go and max(h,w) <= p, error)
            if t:
                finish()
            require(len(epochs) < 256, 'too many epochs')
            west = [[0]*128 for _ in range(h)]
            north = [[0]*128 for _ in range(w)]
            controls = []
            step, lo, hi = 0, 1, 128
        else:
            require(t and h == len(west) and w == len(north), error)
            controls.append(str(go))
        if not go:
            require(not (wm or nm or wa or nb), error)
            continue
        for mask, bus, lanes in ((wm,wa,west), (nm,nb,north)):
            require(mask < 1<<len(lanes) and bus < 1<<(8*len(lanes)), error)
            for i, row in enumerate(lanes):
                byte = (bus >> (8*i)) & 255
                q = step-i
                if mask & (1<<i):
                    require(0 <= q < 128, error)
                    lo = max(lo, q+1)
                    row[q] = byte - 256*(byte >= 128)
                else:
                    require(not byte, error)
                    if q >= 0:
                        hi = min(hi, q)
        step += 1
        lo = max(lo, step-h-w+2)
        require(lo <= hi, error)
    finish()
    return dict(size=p, epochs=epochs)


def drive(p, source):
    return subprocess.run([edges.ROOT/'build/replay', str(p)], input=source.encode('ascii'),
                          check=True, stdout=subprocess.PIPE, timeout=30).stdout.decode('ascii')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('size', type=int)
    parser.add_argument('pins', type=Path)
    parser.add_argument('--compare', type=Path, help='recorded post-edge CSV')
    parser.add_argument('--prefix', type=Path, help='save pins through the first mismatch')
    parser.add_argument('--html', type=Path, help='save interactive comparison')
    args = parser.parse_args()
    with args.pins.open('rb') as f:
        source = f.read(200000*97+8).decode('ascii')
    case = decode(args.size, source)
    result = edges.compare(case, drive(args.size, source))
    require(result['first'] is None, 'C++ replay diverged from prefix sums')
    if args.compare:
        result = edges.compare(case, args.compare.read_bytes().decode('ascii'))
    if args.html:
        edges.write_html(dict(result, packed=True), args.html)
    if args.prefix and result['first']:
        count = result['first']['clock']+1
        with args.prefix.open('xb') as f:
            f.write(('\n'.join([str(count), *source.splitlines()[1:count+1]])+'\n').encode('ascii'))
    print(json.dumps({k: result[k] for k in ('samples','mismatches','first')}))
    return int(result['first'] is not None)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as err:
        print(err, file=sys.stderr)
        sys.exit(2)
