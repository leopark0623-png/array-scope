"""Diagnose a lost or repeated sink sample against a checked AS2 reference."""
import argparse
import json
from pathlib import Path

from verify.peer_audit import FIELDS, LIMIT, audit, integer, parse

COLUMNS = ('valid,ready,word', 'valid,ready,word,toggle', 'valid,ready,word,gray2')


def marker(t, bits):
    if bits == 0:
        return ()
    if bits == 1:
        return (t % 2,)
    return ((0, 1, 3, 2)[t % 4],)


def reference(text, bits):
    """Only the trusted reference can derive ready and the marker from time."""
    if type(bits) is not int or bits not in range(3):
        raise ValueError('expected 0, 1 or 2 marker bits')
    meta, cfg, rows = parse(text)
    if meta[:2] != ['AS2', 'full'] or audit(text).status != 'match':
        raise ValueError('expected a matching full AS2 reference')
    mask = cfg.peer[6]
    samples = []
    for t, (_, _, signals) in enumerate(rows):
        valid = int(signals[FIELDS.index('sink_id')] >= 0)
        ready = int(mask[t % len(mask)])
        if valid * ready != signals[FIELDS.index('accepted')]:
            raise ValueError('inconsistent reference handshake')
        samples.append((valid, ready, signals[FIELDS.index('word')], *marker(t, bits)))
    return samples


def read_samples(text):
    if len(text) > LIMIT or not text.isascii():
        raise ValueError('expected at most 1 MiB of ASCII')
    head, *lines = text.replace('\r\n', '\n').removesuffix('\n').split('\n')
    if head not in COLUMNS or len(lines) > 8193:
        raise ValueError('invalid sink header or length')
    bits = COLUMNS.index(head)
    limits = [1, 1, 2**32-1] + ([2**bits-1] if bits else [])
    rows = []
    for line in lines:
        row = tuple(integer(x, 0, bound) for x, bound in zip(line.split(','), limits, strict=True))
        if not row[0] and row[2]:
            raise ValueError('normalize idle data to zero before comparison')
        rows.append(row)
    return bits, rows


def span(x, i, step):
    """Last inclusive index equal to x[i] in one direction."""
    while 0 <= i+step < len(x) and x[i+step] == x[i]:
        i += step
    return i


def candidates(x, y):
    """Inclusive source ranges. Each block is a Cartesian product minus its diagonal."""
    n, m = len(x), len(y)
    if abs(n-m) > 1:
        return []
    if n != m:
        # Removing any row in the overlap of matching prefix and suffix works.
        long, short = (x, y) if n > m else (y, x)
        hi = next((i for i, pair in enumerate(zip(long, short))
                   if pair[0] != pair[1]), len(short))
        lo = next((i for i in reversed(range(len(short)))
                   if long[i+1] != short[i]), -1) + 1
        if n > m:
            return [{'drop': [lo, hi]}] if lo <= hi else []
        # Undoing a genuine repeat must allow deletion of either copy.
        return [{'repeat': [lo, hi-1]}] if lo < hi else []

    first = next((i for i in range(n) if x[i] != y[i]), None)
    if first is None:
        blocks = []
        i = 0
        while i < n:
            end = span(x, i, 1)
            if end > i:
                blocks.append({'drop': [i, end], 'repeat': [i, end]})
            i = end+1
        return blocks

    last = next(i for i in reversed(range(n)) if x[i] != y[i])
    blocks = []
    # A lost row advances the intervening samples. Repeating first delays them.
    if last+1 < n and all(y[i] == x[i+1] for i in range(first, last+1)):
        blocks.append({'drop': [span(x, first, -1), first],
                       'repeat': [last+1, span(x, last+1, 1)]})
    if first and all(y[i] == x[i-1] for i in range(first, last+1)):
        blocks.append({'repeat': [span(x, first-1, -1), first-1],
                       'drop': [last, span(x, last, 1)]})
    return blocks


def count(block):
    total = 1
    for lo, hi in block.values():
        total *= hi-lo+1
    if block.get('drop') == block.get('repeat'):
        total -= block['drop'][1]-block['drop'][0]+1
    return total


def diagnose(x, y):
    blocks = candidates(x, y)
    size = sum(map(count, blocks))
    status = ('identical' if x == y else 'unexplained' if not size else
              'unique' if size == 1 else 'ambiguous')

    def at(rows, i):
        return rows[i] if i < len(rows) else None

    def transfer(row):
        return row[2] if row and row[0] and row[1] else None

    def window(project):
        for i in range(max(len(x), len(y))):
            if project(at(x, i)) != project(at(y, i)):
                return dict(index=i, history=[dict(index=k, expected=at(x,k), observed=at(y,k))
                                             for k in range(max(0,i-3),i+1)])
        return None

    return dict(status=status, edits=size, ranges=blocks,
                first_sample=window(lambda r:r), first_transfer=window(transfer))


def read(path):
    with path.open('rb') as f:
        return f.read(LIMIT+1).decode('ascii')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('reference', type=Path)
    cli.add_argument('samples', type=Path)
    args = cli.parse_args()
    try:
        bits, y = read_samples(read(args.samples))
        report = diagnose(reference(read(args.reference), bits), y)
    except (OSError, ValueError) as error:
        cli.error(str(error))
    print(json.dumps(report))
    return 0 if report['status'] == 'identical' else 1


if __name__ == '__main__':
    raise SystemExit(main())
