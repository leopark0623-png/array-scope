"""Check discarded input traffic up to the first bank grant, with four fixed banks."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
from random import Random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.input_watch import encode
from examples.launch_restart import (SIGNED, DIFFERENT, DEMO, EXE, NAMES, actions,
                                     audit_suffix, reference, INITIAL, require, rotate)

ODD = ([[-128, 127, 3]], [[1], [2], [3]])
JOBS = (SIGNED, DIFFERENT, ODD, ([[0]], [[-128]]), ([[2], [-1]], [[-3, 4, 5]]))
PINS = ('10', '00101')


def command(width, pins, config, cuts, offset, exe):
    m, delay, a, b, mode = config
    read, reply = pins
    args = [exe, *'--resume 1 --trace 1 --order snake --size 2 --banks 4 --copy-width 2'.split(),
            *'--reset-at 0 --replace 1 --response elastic --return-path tagged --sum-guard 13 --check-inputs 3'.split(),
            '--bandwidth', str(width), '--start-mask', str(m), '--decision-delay', str(delay),
            '--lookup-gaps', f'{a},{b}', '--read-bypass', str(int(mode != 0)),
            '--register-read', str(int(mode == 2)), '--read-ready', rotate(read, offset),
            '--response-ready', rotate(reply, offset), '--write-ready', rotate('001', offset),
            '--commit-ready', rotate('01', offset),
            '--latency', ','.join(map(str, rotate((1, 1, 5), offset)))]
    if cuts:
        args.extend(['--panel-resets', ','.join(map(str, cuts))])
    return args


def simulate(width, pins, config, job, cuts, offset, exe):
    original = ([[0]*len(job[1]) for _ in job[0]], job[1])
    return json.loads(subprocess.check_output(command(width, pins, config, cuts, offset, exe),
                      input=encode(*original)+encode(*job), text=True, timeout=10))


def offers(width, pins, config, job, start):
    """Cold 2x2 tile, in row order. Split each panel separately at the port width."""
    a, b = job
    panels = [('A', [x for row in a[:2] for x in row]),
              ('B', [x for row in b for x in row[:2]])]
    beats = [(name, i, bytes(x % 256 for x in data[i:i+width]).hex())
             for name, data in panels for i in range(0, len(data), width)]
    read, reply = pins
    state, edge = INITIAL, reference(config)
    index = 0
    t = start
    while index < len(beats):
        t += 1
        r, s = int(read[t % len(read)]), int(reply[t % len(reply)])
        symbol, state = edge(state, 2*r+s)
        load = symbol == 'L'
        panel, offset, data = beats[index] if load else ('-', 0, '')
        yield (t, NAMES[symbol.upper()], panel, offset, data, load, bool(load and r),
               r if symbol in 'Rsd' else None, s if symbol in 'Ss' else None)
        index += int(load and r)


def grant(width, pins, config, job, start):
    return list(offers(width, pins, config, job, start))[-1][0]+1


def audit(result, fresh, width, pins, config, job, cuts):
    fields = ('cycle','phase','panel','offset','data','valid','ready','sample_read','sample_ready')
    trace = result['trace']
    losses = []
    start = 0
    for gen, stop in enumerate(cuts, 1):
        count = Counter()
        plan = list(offers(width, pins, config, job, start))
        require(start < stop <= plan[-1][0]+1, ('bad cut', gen, stop))
        for expected in plan:
            t = expected[0]
            if t >= stop:
                break
            row = trace[t]
            observed = tuple(row.get(k) for k in fields)
            require(observed == expected, ('offer', gen, expected, observed))
            require(row['generation'] == gen and row['visible'] == -1 and not row['pending']
                    and not row.get('grants') and not row.get('response'), ('activity', t))
            if expected[6]:
                count[expected[2]] += len(expected[4])//2
        losses.append(dict(generation=gen, cycle=stop, a_bytes=count['A'], b_bytes=count['B']))
        start = stop
    for gen, t in enumerate((0, *cuts)):
        row = trace[t]
        require((row['cycle'],row['generation'],row['phase'],row['valid'],row['ready'],
                 row['data'],row['visible']) == (t,gen,'reset',False,False,'',-1)
                and not row.get('grants') and not row.get('response'), ('reset', t))
    total = sum(e['a_bytes']+e['b_bytes'] for e in losses)
    require(result['panel_resets'] == losses, ('panel losses', losses, result['panel_resets']))
    require(result['discarded_input_bytes'] == total, 'discarded bytes')
    require(result['transaction']['discarded_bytes'] == 0, 'unexpected output loss')
    accepted = sum(len(e['data'])//2 for e in trace if e['panel'] in ('A','B') and e['ready'])
    require(accepted == result['stats']['read_bytes'], 'bus accounting')
    first = next(e['cycle'] for e in trace if 'grants' in e)
    require(first == grant(width, pins, config, job, start), ('first grant', first))
    audit_suffix(result, fresh, cuts, job, discarded=total)


def verify(cuts, width=2, pins=PINS, config=DEMO, job=SIGNED, exe=EXE, baseline=None):
    result = simulate(width, pins, config, job, cuts, 0, exe)
    fresh = simulate(width, pins, config, job, (), cuts[-1], baseline or exe)
    audit(result, fresh, width, pins, config, job, cuts)
    return result


def summary(r):
    stats = r['stats']
    trace = r['trace']
    last = r['panel_resets'][-1]['cycle']
    grant_clock = next(e['cycle'] for e in trace if 'grants' in e)
    return dict(width=r['bandwidth'], reset=last, lost=r['discarded_input_bytes'],
                a=r['panel_resets'][-1]['a_bytes'], b=r['panel_resets'][-1]['b_bytes'],
                reads=stats['read_bytes'], commit=r['transaction']['commit_cycle'],
                grant=grant_clock,
                accepted=next(e['cycle'] for e in trace[last+1:] if e['panel']=='A' and e['ready']),
                advance=next(e['cycle'] for e in trace if e['phase']=='mac'),
                prefix=actions(r)[:last+1], retry=actions(r)[last+1:grant_clock])


def sweep(exe=EXE, baseline=None):
    records = []
    counts = Counter()
    for width, job, read, reply in product((1,2,4), JOBS, ('10','01','10001'), ('10100','00101')):
        config = DEMO if len(read)==2 else (3,2,1,0,0)
        pins = read, reply
        limit = grant(width, pins, config, job, 0)
        for t in range(1, limit+1):
            r = verify((t,), width, pins, config, job, exe, baseline)
            counts[width] += 1
            if job == SIGNED and pins == PINS:
                item = summary(r)
                # Keep the actual reset time and change only the policy
                # for a separate post-reset job at the same pin phases.
                for name, policy in [('shared', (3,2,1,0,0)), ('immediate', (0,0,0,0,0))]:
                    alt = simulate(width, pins, policy, job, (), t, baseline or exe)
                    require(alt['c'] == r['c'], ('control matrix', name))
                    item[name] = alt['transaction']['commit_cycle'] + t
                records.append(item)
    print(sum(counts.values()), 'single cuts by width', dict(counts))
    rng = Random(238)
    for i in range(256):
        width, job = rng.choice((1,2,4)), rng.choice(JOBS)
        pins = rng.choice(('01','10','10001','00000001')), rng.choice(('00001','111','10100'))
        mode = rng.randrange(3) if len(pins[0]) == 2 else 0
        config = rng.choice((0,3,5,127)), rng.randrange(int(mode!=0), 5), rng.randrange(3), 2, mode
        cuts = []
        for _ in range(2+i%7):
            start = cuts[-1] if cuts else 0
            limit = grant(width, pins, config, job, start)
            cuts.append(rng.randint(start+1, limit))
        verify(cuts, width, pins, config, job, exe, baseline)
    print('256 irregular histories matched')
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', default=EXE)
    parser.add_argument('--baseline', help='optional previous flight binary for fresh runs')
    parser.add_argument('--check-demo', action='store_true')
    parser.add_argument('--width', type=int, choices=(1,2,4), default=2)
    parser.add_argument('--resets', type=int, nargs='+')
    args = parser.parse_args()
    if args.resets:
        if args.check_demo:
            parser.error('demo verification requires the sweep')
        run = verify(args.resets, args.width, exe=args.exe, baseline=args.baseline)
        print(json.dumps({k:run[k] for k in ('panel_resets','discarded_input_bytes','stats','transaction','c')}, indent=2))
    else:
        records = sweep(args.exe, args.baseline)
        if args.check_demo:
            page = (ROOT/'panel-restart.html').read_text()
            embedded = page.split('id="records">',1)[1].split('</script>',1)[0]
            require(json.loads(embedded) == records, 'stale panel replay')
        print('replay cases', len(records))
