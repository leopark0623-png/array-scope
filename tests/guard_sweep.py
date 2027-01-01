"""Vary only input phase and the output mask within each fixed workload."""
from collections import Counter
import json
import sys

from pin_reference import check
from test_stream_pins import demo
from guarded import POLICIES, chain, gain, shared, pending


def compare(job):
    runs = []
    for policy in POLICIES:
        case = dict(job, pack_ahead=policy)
        run = demo.capture(**case)
        check(case, run)
        runs.append(run)
    for r in runs[1:]:
        for key in ('stores', 'bank_reads'):
            if [v[1:] for v in runs[0][key]] != [v[1:] for v in r[key]]:
                raise AssertionError(key)
        if r['c'] != runs[0]['c']:
            raise AssertionError('matrix')
    if job['bus'] == 'parallel' and runs[1] != runs[2]:
        raise AssertionError('guard active on independent channels')
    return runs


def sweep():
    for case in (shared, chain):
        for bus in ('priority', 'parallel'):
            counts = Counter()
            for phase in range(7):
                for n in range(1, 32):
                    job = case(format(n, '05b'), phase, bus)
                    a, b, c = [len(r['trace']) for r in compare(job)]
                    counts[a-b, a-c] += 1
            print(case.__name__, bus, flush=True)
            for column in (0, 1):
                print([sum(v for k, v in counts.items() if (k[column] > 0)-(k[column] < 0) == sign)
                       for sign in (1, 0, -1)], flush=True)
            print('guard alone slower', sum(v for (x, y), v in counts.items() if x >= 0 > y),
                  'guard beats both', sum(v for (x, y), v in counts.items() if y > max(0, x)), flush=True)


def replay():
    data = []
    for case in (chain, shared, gain, pending):
        for bus in ('priority', 'parallel'):
            job = dict(case(), bus=bus)
            records = []
            for run in compare(job):
                reads = Counter(row[0] for row in run['bank_reads'])
                returns = Counter(row[0] for row in run['bank_returns'])
                rows = []
                for e in run['trace']:
                    t = e['cycle']
                    inp = e.get('input', e)
                    source = ''
                    if inp['panel'] in ('A', 'B'):
                        status = 'denied' if inp.get('contended') else 'read' if inp['ready'] else 'wait'
                        source = f"{status} {inp['panel']}{inp['target']}+{inp['offset']}"
                    out = ''
                    if e['panel'] == 'C':
                        out = ('write' if e['ready'] else 'hold')+f" C{e['tile']}+{e['offset']}"
                    rows.append([e['tile'], e['phase'], source, out, reads[t], returns[t]])
                records.append(rows)
            data.append([job['read'], job['write'], records])
    return json.dumps(data, separators=(',', ':'))


if __name__ == '__main__':
    sweep()
    path = demo.ROOT/'guarded.html'
    before, middle = path.read_text().split('<script id="data" type="application/json">')
    old, after = middle.split('</script>', 1)
    value = replay()
    if sys.argv[1:] == ['--write']:
        path.write_text(before+'<script id="data" type="application/json">'+value+'</script>'+after)
    elif old != value:
        raise AssertionError('replay out of date')
