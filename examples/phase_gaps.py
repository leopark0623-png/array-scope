"""Compose moving-phase C++ jobs with periodic scheduler gaps after commit."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.phase_chain import CASES, PERIOD, WARM, d, duration, measure

SPREAD = (0,)*15 + (2,)
BATCH = (0,)*31 + (6,)
ODD = (0,)*15 + (1,)
MIXED = (0, 1, 0, 3, 2, 0, 0)
PATTERNS = dict(spread=SPREAD, batch=BATCH, odd=ODD, mixed=MIXED, none=(0,))


def validate(rows):
    if len(rows) != PERIOD:
        raise ValueError('need every launch phase')
    for p, row in enumerate(rows):
        if len(row) != len(CASES) or any(type(t) is not int or t <= 0 or
                                         (p+t) % 2 for t in row):
            raise ValueError(f'invalid durations at phase {p}')


def check(case, gaps):
    if type(case) is not int or case not in range(len(CASES)):
        raise ValueError('invalid policy')
    if not isinstance(gaps, (tuple, list)) or not gaps or any(
            type(g) is not int or g < 0 for g in gaps):
        raise ValueError('need a nonempty pattern of nonnegative clock counts')


def orbit(rows, start, case, gaps):
    """Use a validated table. Each prefix ends immediately after commit."""
    check(case, gaps)
    if type(start) is not int or start not in range(PERIOD):
        raise ValueError('invalid initial phase')
    elapsed = [0, rows[start][case]]
    seen = {}
    cursor = 0
    while True:
        boundary = (start + elapsed[-1]) % PERIOD
        key = boundary, cursor
        if key in seen:
            return elapsed, seen[key]
        seen[key] = len(elapsed)-1
        gap = gaps[cursor]
        launch = (boundary + gap) % PERIOD
        elapsed.append(elapsed[-1] + gap + rows[launch][WARM[case]])
        cursor = (cursor + 1) % len(gaps)


def blocks(rows, case, gaps, count):
    """Independent reference. Compose full gap words by squaring, then a tail."""
    check(case, gaps)
    if type(count) is not int or count < 0:
        raise ValueError('invalid count')
    if not count:
        return [0]*PERIOD
    warm = [r[WARM[case]] for r in rows]

    def append(prefix, suffix):
        return [t + suffix[(p+t) % PERIOD] for p, t in enumerate(prefix)]

    def follow(prefix, word):
        for gap in word:
            prefix = append([t+gap for t in prefix], warm)
        return prefix

    result = [r[case] for r in rows]
    n, tail = divmod(count-1, len(gaps))
    if n:
        step = follow([0]*PERIOD, gaps)
        while n:
            if n & 1:
                result = append(result, step)
            step = append(step, step)
            n //= 2
    return follow(result, gaps[:tail])


def page_data(name):
    page = (ROOT/name).read_text(encoding='utf8')
    return page.split('<script id="data" type="application/json">')[1].split('</script>')[0]


def phase_only(path):
    """Negative control only. Incorrectly assume every repeated boundary is a loop."""
    elapsed, _ = path
    seen = {}
    for j, t in enumerate(elapsed[1:], 1):
        # Adding the same initial offset preserves collisions.
        phase = t % PERIOD
        if phase in seen:
            return elapsed[:j+1], seen[phase]
        seen[phase] = j
    raise AssertionError('expected a repeated phase')


def audit(rows):
    validate(rows)
    d.require(rows[::2] == json.loads(page_data('phase-chain.html'))['moving'],
              'even launches no longer match the gapless model')
    outcomes = {}
    for name, gaps in PATTERNS.items():
        times, faulty = [], []
        for case in range(len(CASES)):
            paths = [orbit(rows, p, case, gaps) for p in range(PERIOD)]
            faulty.append([duration(phase_only(path), 64) for path in paths])
            for n in sorted({1, len(gaps), len(gaps)+1, 64, 1000000}):
                predicted = [duration(path, n) for path in paths]
                d.require(predicted == blocks(rows, case, gaps, n), (name, case, n))
                if n == 64:
                    times.append(predicted)
        gains = [a-b for a, b in zip(times[1], times[3])]
        outcomes[name] = gains
        wrong = [a-b for a, b in zip(faulty[1], faulty[3])]
        print(name, 'phase-only wrong margins', sum(a != b for a, b in zip(gains, wrong)),
              'opposite winners', sum(a*b < 0 for a, b in zip(gains, wrong)))
        print(name, '64 jobs at zero', times[1][0], times[3][0], 'wins/ties/losses',
              sum(g > 0 for g in gains), gains.count(0), sum(g < 0 for g in gains))
    print('strict switches at equal idle budget',
          sum(a*b < 0 for a, b in zip(outcomes['spread'], outcomes['batch'])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', type=Path, help='write fresh table to a new file')
    parser.add_argument('--audit-page', action='store_true')
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=5) as pool:
        data = list(pool.map(measure, product((True,), range(PERIOD)), chunksize=8))
    audit(data)
    encoded = json.dumps(data, separators=(',', ':'))
    if args.json:
        with args.json.open('x', encoding='utf8') as f:
            f.write(encoded)
    if args.audit_page:
        d.require(page_data('phase-gaps.html') == encoded, 'stale flight data')
        print('Verified', len(CASES)*PERIOD, 'C++ flights against the page')
