"""Audit ordered installation captures against an exhaustive fault dictionary."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.payload import faults, inject, observe, scan, scan_inputs
from verify.split_k import run
from verify.dropout import REDUNDANT, PROBES, diagnose
from verify.diagnose import require


def without(rows, index):
    return rows if index is None else rows[:index] + rows[index+1:]


def audit(rows, baseline):
    # Compare entire edited records, independently of bit histories and alignment.
    captures = {('match',): rows}
    captures.update((case, inject(rows, case)) for case in faults())
    require(len(captures) == 1458, 'incomplete dictionary')
    totals = []
    for skip in [None, *range(len(rows))]:
        groups = defaultdict(set)
        for case, capture in captures.items():
            key = tuple(map(tuple, without(capture, skip)))
            groups[key].add(case)
        unique = hidden = 0
        for key, group in groups.items():
            lost, actual = diagnose(key, baseline=baseline)
            require(lost == (None if skip is None else skip+1), 'wrong loss position')
            require(len(actual) == len(group) and set(actual) == group, 'candidate mismatch')
            if ('match',) in group:
                hidden = len(group)-1
            elif len(group) == 1:
                unique += 1
        totals.append([unique, 1457-unique-hidden, hidden])
    return totals


def logger_example(plan, binary):
    args, opts = scan_inputs(plan)
    good = run(*args, **opts, observe='data')
    bad = run(*args, **opts, observe='data', binary=binary)
    reference = good.pop('descriptor_state')
    captured = bad.pop('descriptor_state')
    require(good == bad, 'logger changed execution')
    require(len(reference) == len(captured)+1, 'expected one missing sample')
    # Extract only active fields. Discard timestamps and IDs before diagnosis.
    installed = [row[8:] for row in captured if bad['events'][row[0]][0] == 'I']
    rows = installed[:-1]  # omit the terminal sentinel
    require(rows == without(inject(plan, ('copy', 'M0', 'M1')), 4), 'logger disagreement')
    return rows


def main(write):
    from wide_mutation import mutant
    with mutant('logger') as binary:
        for name, plan in [('six', PROBES), ('seven', REDUNDANT)]:
            save('lost-'+name+'.json', logger_example(plan, binary), write)

    results = {}
    for label, plan in [('six', PROBES), ('seven', REDUNDANT)]:
        rows = scan(plan)
        require(rows == list(map(list, plan)), 'scan disagreement')
        if plan == REDUNDANT:
            full, clocks = observe(plan)
            require(rows == full, 'full installation mismatch')
            print('seven complete products', clocks)
        counts = audit(rows, plan == PROBES)
        require(counts[0] == [1457, 0, 0], 'complete capture failed')
        if plan == REDUNDANT:
            require(all(r == counts[0] for r in counts), 'lost coverage')
        print(label, counts)
        results[label] = dict(rows=rows, counts=counts)
    save('lost-data.js', results, write, 'const lossData = ', ';')


def save(name, obj, write, prefix='', suffix=''):
    data = prefix + json.dumps(obj, separators=(',', ':')) + suffix + '\n'
    path = ROOT / 'examples' / name
    if write:
        path.write_text(data)
    require(path.read_text() == data, 'stale '+name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    main(parser.parse_args().write)
