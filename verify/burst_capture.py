"""Count possible sink recordings with up to three losses and one duplicate."""
import argparse
import json
from pathlib import Path

from verify.sample_gap import integer, read, read_samples, reference


def boundaries(rows):
    """Cut before the first repeated symbol in each frame."""
    seen = set()
    cuts = []
    for i, row in enumerate(rows):
        if row in seen:
            cuts.append(i)
            seen.clear()
        seen.add(row)
    return cuts


def read_offsets(text):
    header, *lines = text.replace('\r\n','\n').removesuffix('\n').split('\n')
    if header != 'before,offset' or len(lines) > 8191:
        raise ValueError('invalid offset header or size')
    offsets = {}
    last = 0
    for line in lines:
        edge, delta = line.split(',')
        edge = integer(edge, last+1, 8191)
        if delta not in ('-3','-2','-1','0','1'):
            raise ValueError('offset outside the capture budget')
        offsets[edge] = int(delta)
        last = edge
    return offsets


def analyze(x, y, offsets=None):
    """State (losses, doubles) determines the cursor after i source rows.

    Keep the exact path count and up to two concrete histories per state.
    Every history in a state has identical legal suffixes.
    """
    offsets = {} if offsets is None else offsets
    for edge, delta in offsets.items():
        if (type(edge) is not int or not 0 < edge < len(x) or
                type(delta) is not int or not -3 <= delta <= 1):
            raise ValueError('invalid boundary or offset')
    # Each witness stores only the dropped indices and the one doubled index.
    live = {(0, 0): (1, [((), None)])}
    for i, row in enumerate(x):
        following = {}
        for (lost, twice), (ways, examples) in live.items():
            j = i + twice - lost
            for copies in range(3):
                # Check one additional observed row per iteration. A mismatch
                # also rules out every larger copy count for this source.
                if copies and (j+copies > len(y) or y[j+copies-1] != row):
                    break
                d, r = lost + (copies == 0), twice + (copies == 2)
                if d > 3 or r > 1 or offsets.get(i+1, r-d) != r-d:
                    continue
                # Bounds on final length after using the remaining budget.
                if not len(x)-3+r <= len(y) <= len(x)+1-d:
                    continue
                total, saved = following.get((d, r), (0, []))
                for missing, double in examples[:2-len(saved)]:
                    saved.append((missing+(i,) if copies == 0 else missing,
                                  i if copies == 2 else double))
                following[d, r] = total+ways, saved
        live = following
        if not live:
            break

    count = 0
    witnesses = []
    for (d, r), (ways, examples) in live.items():
        if len(x)+r-d == len(y):
            count += ways
            witnesses.extend(dict(drop=list(ds), repeat=k) for ds,k in examples)
    status = ('unexplained' if not count else 'ambiguous' if count > 1 else
              'clean' if x == y else 'unique')
    return dict(status=status, histories=count, witnesses=witnesses[:2])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('reference', type=Path)
    cli.add_argument('samples', type=Path)
    cli.add_argument('--offsets', type=Path, help='trusted recorder counts at source boundaries')
    args = cli.parse_args()
    try:
        bits, y = read_samples(read(args.samples))
        x = reference(read(args.reference), bits)
        offsets = read_offsets(read(args.offsets)) if args.offsets else {}
        report = analyze(x, y, offsets)
    except (OSError, ValueError) as error:
        cli.error(str(error))
    print(json.dumps(report))
    return 0 if report['status'] == 'clean' else 1


if __name__ == '__main__':
    raise SystemExit(main())
