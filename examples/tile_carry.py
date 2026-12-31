"""Generate synthetic scheduler captures and a compact offline comparison."""
import itertools
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / 'build/tile-carry'


def encode(a, b, side=2, width=8, stage=0, cache=2, stalls=0, reset=-1, order='row'):
    header = [side,width,stage,cache,stalls,reset,order,len(a),len(b),len(b[0])]
    return ' '.join(map(str, header + [v for row in a+b for v in row])) + '\n'


def capture(**cfg):
    result = subprocess.run([EXE], input=encode(**cfg), text=True, check=True,
                            capture_output=True)
    bus, runs, samples = [], {}, []
    for line in result.stdout.splitlines():
        kind, *fields = line.split()
        if kind == 'bus':
            bus.append([fields[0], *map(int,fields[1:])])
        elif kind in ('clear','carry'):
            runs[kind] = (samples,list(map(int,fields)))
            samples = []
        else:
            samples.append([kind,*map(int,fields)])
    if samples or list(runs) != ['clear','carry']:
        raise ValueError('incomplete trace')
    return bus, runs


def fixture(pattern, order, width, stage, stalls):
    if pattern == 'repeat':
        a = [[-i-1,0]*8 for i in range(5)]
        b = [[-j-1 for j in range(5)] for _ in range(16)]
    else:
        a = [[(17*i+29*q)%255-127 or 1 for q in range(16)] for i in range(5)]
        b = [[(43*j+31*q)%255-127 or -1 for j in range(5)] for q in range(16)]
    return dict(a=a, b=b, order=order, width=width, stage=stage, stalls=stalls)


def sweep():
    return itertools.product(('repeat','dense'), ('row','col','snake'), (2,8), (0,64), (0,1))


def panel():
    records = {}
    for params in sweep():
        _, runs = capture(**fixture(*params))
        clear, carry = [runs[m][1] for m in ('clear','carry')]
        records['/'.join(map(str,params))] = clear[:9] + carry[6:9]
    witness = []
    for reset in (-1,1):
        _, runs = capture(a=[[1]], b=[[-16,15]], side=1, reset=reset)
        witness.append(runs)
    return dict(records=records, witness=witness)


if __name__ == '__main__':
    data = panel()
    if sys.argv[1:] == ['--json']:
        print(json.dumps(data,separators=(',',':')))
    else:
        print('pattern/order/BperClock/stage/stalls  clocks read write hidden peakBytes terms'
              '  clearTotal clearMax clearEnable  carryTotal carryMax carryEnable')
        for key, values in data['records'].items():
            print(key,*values)
