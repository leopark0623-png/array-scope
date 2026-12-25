"""Locate a missing installation and identify one persistent descriptor fault."""
import argparse
import json
from pathlib import Path

from verify.wiring import LINES, NAMES, WIDTHS, PROBES

# Each bit is high in two or four rows, with a unique set of positions.
REDUNDANT = ((15, 2357, 12, 28), (3, 2191, 6, 59), (16, 1929, 14, 128),
             (15, 4096, 16, 128), (9, 2665, 16, 83), (10, 3162, 15, 10),
             (16, 4096, 11, 126))


def distance(a, b):
    return sum((x ^ y).bit_count() for x, y in zip(a, b))


def align(samples, plan):
    if not isinstance(samples, (list, tuple)) or len(samples) not in (len(plan), len(plan)-1):
        raise ValueError('expected the complete scan or one missing row')
    indices = []
    for row in samples:
        # A faulty observation may be an illegal shape. Check widths, not legality.
        if (not isinstance(row, (list, tuple)) or len(row) != 4 or
                any(type(x) is not int or not 0 <= x < 1 << w for x, w in zip(row, WIDTHS))):
            raise ValueError('expected four integers with unused bits clear')
        near = [i for i, ref in enumerate(plan) if distance(row, ref) <= 2]
        if len(near) != 1:
            raise ValueError('cannot align sample to a unique job')
        if indices and near[0] <= indices[-1]:
            raise ValueError('duplicate or reordered job')
        indices.append(near[0])
    return indices


def diagnose(samples, *, baseline=False):
    """Return the one-based loss position and every compatible explanation."""
    plan = PROBES if baseline else REDUNDANT
    indices = align(samples, plan)
    missing = next((i+1 for i in range(len(plan)) if i not in indices), None)

    def columns(rows):
        return [tuple((row[f] >> b) & 1 for row in rows) for f, b in LINES]

    want = columns([plan[i] for i in indices])
    got = columns(samples)
    changed = [i for i in range(len(want)) if want[i] != got[i]]
    candidates = []
    if len(changed) <= 1:
        if not changed:
            candidates.append(('match',))
        # With an incomplete baseline even an unchanged capture can hide faults.
        for i in changed or range(len(want)):
            for v in (0, 1):
                if got[i] == (v,) * len(indices):
                    candidates.append(('stuck', NAMES[i], v))
            for j, source in enumerate(want):
                if i != j and got[i] == source:
                    candidates.append(('copy', NAMES[i], NAMES[j]))
                    if not changed and i < j:
                        candidates.append(('swap', NAMES[i], NAMES[j]))
    elif len(changed) == 2:
        i, j = changed
        if got[i] == want[j] and got[j] == want[i]:
            candidates.append(('swap', NAMES[i], NAMES[j]))
    return missing, candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('samples', type=Path)
    parser.add_argument('--baseline', action='store_true', help='expect the original six-job plan')
    args = parser.parse_args()
    try:
        rows = json.loads(args.samples.read_text())
        missing, cases = diagnose(rows, baseline=args.baseline)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    status = ('unclassified' if not cases else 'ambiguous' if len(cases) > 1
              else 'match' if cases == [('match',)] else 'fault')
    print(json.dumps(dict(missing=missing, status=status, candidates=cases)))
    return {'match': 0, 'fault': 1, 'ambiguous': 3, 'unclassified': 4}[status]


if __name__ == '__main__':
    raise SystemExit(main())
