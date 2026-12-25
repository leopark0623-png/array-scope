"""Compare two round-robin rules on matched split-K workloads."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.return_lane import CASE, checked
from examples.lane_reset import CASE as DOT
from verify.recovery_history import history
from verify.return_lane import audit

MODES = ('rr', 'rr-all')


def config(mask, delay, small=False):
    return dict(refill='dual', queue=(2 if small else 5, (1,), mask),
                posted=('retain', 1 if small else 10, (delay,), mask))


def measure(job, delay):
    """Constant delays, no resets. Measure from eligibility through service."""
    spills = [end-start-delay for start,end,*_ in history(job)]
    pending, panels, sources = {}, [], []
    for t,e in enumerate(job['events']):
        if e[0] == 'X':
            raise ValueError('uninterrupted run required')
        if e[0] == 'Q':
            if e[7]:
                if e[6] not in pending:
                    raise ValueError('panel without issue')
                panels.append(t-pending.pop(e[6])-1)
            if e[5]:
                if e[4] in pending:
                    raise ValueError('duplicate panel')
                pending[e[4]] = t
        if e[0] in ('R','Y','K') and e[4]:
            sources.append(e[0])
    if pending or not panels or not spills or min(panels+spills) < 0:
        raise ValueError('incomplete or premature service')
    if job['bytes']['R'] != sources.count('R') * (4 if len(job['c']) == 1 else 8):
        raise ValueError('reload mismatch')
    return [job['cycles'], max(panels), max(spills), ''.join(sources)]


def compare_turns(mask, delay, small=False):
    case = DOT if small else CASE
    opts = config(mask, delay, small)
    a,b = [checked(case, **opts, lane=mode) for mode in MODES]
    if a['c'] != b['c'] or a['scratch'] != case[-1] or b['scratch'] != case[-1]:
        raise ValueError('unmatched jobs')
    first = next((x[0] for x,y in zip(a['lane'],b['lane']) if x != y), -1)
    if first < 0:
        if a != b:
            raise ValueError('divergence without grant change')
    else:
        # Both traces are fair. Cross-check that the monitor distinguishes
        # which policy generated each one at the very first different offer.
        for job,wrong in zip((a,b), reversed(MODES)):
            try:
                audit(job, opts['queue'], opts['posted'], wrong)
            except ValueError as exc:
                if str(exc) != f'clock {first} wrong round-robin selection':
                    raise
            else:
                raise ValueError('wrong policy accepted')
    return [first, measure(a,delay), measure(b,delay)]


def sweep(small=False):
    data = {}
    counts = [0,0,0]
    earliest = []
    for number in range(1,32):
        mask = format(number,'05b')
        data[mask] = []
        for delay in range(1,17):
            first,a,b = compare_turns(mask,delay,small)
            data[mask].append([first,a,b])
            if first >= 0:
                earliest.append((first,mask,delay))
            counts[1 + (a[0]>b[0]) - (a[0]<b[0])] += 1
    print('scalar' if small else 'matrix', 'different',len(earliest),
          'rr wins / ties / rr-all wins',counts,'first',min(earliest))
    return data


def table(data):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['ready','delay','first_difference']+
                    [m+'_'+k for m in MODES for k in ('cycles','panel_max_wait','spill_max_wait','sources')])
    for mask,rows in data.items():
        for delay,(first,a,b) in enumerate(rows,1):
            writer.writerow([mask,delay,first,*a,*b])
    return out.getvalue()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    matrix = sweep()
    scalar = sweep(True)
    fixtures = {'turns.csv':table(matrix), 'turns-dot.csv':table(scalar),
                'turns.js':'const turnGrid = '+json.dumps(matrix,separators=(',',':'))+';\n'}
    for name,content in fixtures.items():
        path = ROOT/'examples'/name
        if args.write:
            path.write_text(content,encoding='utf8')
        elif path.read_text(encoding='utf8') != content:
            raise ValueError('stale '+name)
