"""Audit and conservatively pad a periodic ArrayScope bank latency table."""
import argparse
import json


def analyse(table):
    """Return the least periodic upper bound with nondecreasing due clocks."""
    if (type(table) not in (list, tuple) or not 1 <= len(table) <= 64 or
            any(type(x) is not int or not 1 <= x <= 64 for x in table)):
        raise ValueError('expected 1 to 64 integer latencies of 1 to 64 clocks')
    n = len(table)
    # A drop of one gives a tie. Check the last-to-first transition too.
    reversals = [i for i, x in enumerate(table) if x > 1 + table[(i+1) % n]]
    carry = 0
    padded = []
    for t in range(2*n):
        carry = max(table[t % n], carry-1)
        if t >= n:
            padded.append(carry)
    return dict(reversals=reversals, padded=padded,
                added=sum(padded)-sum(table))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('table', help='comma-separated latencies in issue phase order')
    parser.add_argument('--emit', action='store_true', help='print only the padded --latency value')
    args = parser.parse_args()
    try:
        result = analyse([int(x) for x in args.table.split(',')])
    except ValueError as exc:
        parser.error(str(exc))
    print(','.join(map(str, result['padded'])) if args.emit else json.dumps(result))
