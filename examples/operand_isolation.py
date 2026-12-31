"""Reproducible C++ captures for the offline inspector."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "build/operand-isolation"


def encode(d, a, b, ops):
    header = [d, len(a), len(b[0]), len(b), ops]
    return ' '.join(map(str, header + [x for row in a + b for x in row])) + '\n'


def capture(d, a, b, ops):
    result = subprocess.run([EXE], input=encode(d, a, b, ops), text=True,
                            capture_output=True, check=True)
    rows = [list(map(int, line.split())) for line in result.stdout.splitlines()]
    return dict(d=d, a=a, b=b, ops=ops + 'C', totals=rows.pop(), rows=rows)


def fixtures():
    varied = [[0 if q % 3 == 0 else (q*17+r) % 256 - 128 for q in range(16)]
              for r in range(2)]
    const = [[-1, -1] for _ in range(16)]
    alternating = [[-1, 0] * 8 for _ in range(2)]
    changing = [[(q*57+c) % 256 - 128 for c in range(2)] for q in range(16)]
    yield 2, alternating, const, 'A' * 18
    yield 2, varied, const, 'A' * 18
    yield 2, varied, changing, 'A' * 18
    yield 2, [[-128, 0, 127], [1, -1, 0]], [[-128], [-1], [127]], 'AAHRAHHAAA'


if __name__ == '__main__':
    data = [capture(*case) for case in fixtures()]
    if sys.argv[1:] == ['--json']:
        print(json.dumps(data, separators=(',', ':')))
    else:
        print('products  direct/en  clamp/en  hold/en  outputs')
        for sample in data:
            print(*sample['totals'])
