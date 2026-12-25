"""Compare independent browser predictions with C++ and the Python calendar."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.pair_replay import replay

CSV = ROOT / 'examples/read-boundary.csv'


def observe(reset, delay, mask, keep):
    row, issues, job = replay('alternate', 2 if keep else 3, mask, reset,
                              {(1, 1, 2, 'R'): delay}, keep)
    receipts = {r[1]:r[0] for r in job['returns']}
    old = [(t, receipts[i]) for i, (t, key, _) in enumerate(issues)
           if key == (1, 1, 2, 'R')]
    final = [[t, receipts[i]] for i, (t, key, _) in enumerate(issues) if key[0] == 2]
    result = max(t for t, e in enumerate(job['events']) if e[0] == 'C')
    if len(old) > 1 or row['full']:
        raise ValueError('workload exceeded predictor assumptions')
    return dict(issue=old[0][0] if old else None, reply=old[0][1] if old else None,
                result=result, commit=row['commit'], stalls=row['conflict'], final=final)


def samples(quick):
    for mask in ('1', '0001'):
        for x in range(23, 39):
            delays = range(1, 65)
            if quick:
                delays = (1, 64) if x in (30, 31, 34, 35) else ()
                if x == 31:
                    delays = (1, 18, 20, 39, 40, 45, 46, 64)
            for d in delays:
                yield [x, d, mask, *(observe(x, d, mask, keep) for keep in (True, False))]


def summary(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['mask','reset','keep_wins','ties','slot_wins','first_tie',
                     'first_slot_win','min_keep_saving','max_keep_saving'])
    for mask in ('1', '0001'):
        for x in range(23, 39):
            scores = {d:b['commit']-a['commit'] for edge,d,m,a,b in rows
                      if edge == x and m == mask}
            if sorted(scores) != list(range(1,65)):
                raise ValueError('incomplete delay range')
            ties = [d for d,s in scores.items() if s == 0]
            losses = [d for d,s in scores.items() if s < 0]
            writer.writerow([mask,x,sum(s > 0 for s in scores.values()),len(ties),
                             len(losses),min(ties, default=''),min(losses, default=''),
                             min(scores.values()),max(scores.values())])
    return out.getvalue()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ('quick', 'check', 'write'):
        modes.add_argument('--'+mode, action='store_true')
    args = parser.parse_args()
    rows = list(samples(args.quick))
    subprocess.run(['node', 'tests/read_boundary.cjs', '--quick' if args.quick else '--full'],
                   cwd=ROOT, input=json.dumps(rows), text=True, check=True, timeout=60)
    if not args.quick:
        data = summary(rows)
        if args.write:
            CSV.write_text(data, encoding='utf-8')
        elif CSV.read_text(encoding='utf-8') != data:
            raise ValueError('changed boundaries')
        print(data, end='')
