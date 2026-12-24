"""A reset crossing a write acknowledgement, with an isolated negative control."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.split_k import run, expected, compare

DOT = ([[2, 3, 4]], [[5], [7], [11]], 1, 2)
SERVICE = ((1, 1, 8, 1, 1, 1, 1), '1')
POLICIES = ('drain', 'fence')


def audit(args, **options):
    job = run(*args, **options)
    compare(job, expected(*args, **options))
    return job


def witness():
    jobs = {policy: audit(DOT, reset=13, spill=(policy, *SERVICE)) for policy in POLICIES}
    # Permit a second request while the pre-reset store is still pending.
    source = (ROOT/'src/spill_port.hpp').read_text()
    site = '\n        fence(clk);\n'
    if source.count(site) != 1:
        raise ValueError('fence site changed')
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        (tmp/'spill_port.hpp').write_text(source.replace(site, '\n'))
        (tmp/'split_k.cpp').write_bytes((ROOT/'src/split_k.cpp').read_bytes())
        binary = tmp/'fault'
        subprocess.run([*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22', '-I', ROOT/'src', tmp/'split_k.cpp',
                        '-o', binary], check=True)
        jobs['fault'] = run(*DOT, reset=13, spill=('fence', *SERVICE), binary=binary)
    try:
        compare(jobs['fault'], jobs['fence'])
    except ValueError as err:
        if not str(err).startswith('clock 18 '):
            raise
    else:
        raise ValueError('missed stale write')
    if [j['c'][0] for j in jobs.values()] != [75, 75, 96]:
        raise ValueError('unexpected dot products')
    return jobs


def study():
    # Three passes, four resident words and three spilled beats including an odd tail.
    a = [[1,-2,3,4,5,6,7], [2,3,5,6,1,9,-1], [-7,6,5,4,3,-2,1]]
    b = [[t,-t,10] for t in range(7)]
    args = (a, b, 3, 58, ('101','10','001'))
    opts = dict(refill='shared', queue=(3, (4,1,2), '01'))

    def attempt(t, policy):
        return audit(args, reset=t, spill=(policy, (13,2,31,1), '101'), **opts)

    clean = attempt(-1, 'drain')
    rows = []
    clocks = 0
    for t, event in enumerate(clean['events']):
        left, right = (attempt(t, policy) for policy in POLICIES)
        for job in (left, right):
            if (job['events'][:t] != clean['events'][:t] or job['events'][t][0] != 'X'
                    or job['resets'] != 1 or job['c'] != clean['c']):
                raise ValueError(('bad restart', t))
            clocks += job['cycles']
        if left['bytes'] != right['bytes'] or left['stale_completion'] != right['stale_completion']:
            raise ValueError(('unmatched service', t))
        rows.append([event[0], left['stale_completion'], left['cycles'], right['cycles']])
    delta = [l-r for _, _, l, r in rows]
    print(len(rows), 'reset edges,', clocks, 'replayed clocks,',
          sum(x>0 for x in delta), 'wins,', sum(x<0 for x in delta), 'losses,',
          max(delta), 'peak savings at', delta.index(max(delta)))
    return dict(witness=witness(), rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = 'const spill = ' + json.dumps(study(), separators=(',', ':')) + ';\n'
    path = Path(__file__).with_suffix('.js')
    if args.check:
        if path.read_text() != data:
            raise ValueError('spill example changed')
    else:
        with path.open('x') as out:
            out.write(data)
