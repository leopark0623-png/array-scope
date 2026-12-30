"""Compare interrupted launches with independent pin timing and fresh workloads."""
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
import argparse
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from examples.input_watch import DIFFERENT, EXE, SMALL, execute, matmul
from examples.launch_gate import DEMO, INITIAL, masks, reference

SIGNED = ([[-128, 127, 1], [0, -1, 2], [127, 0, -128]],
          [[127, -128, 3], [-128, 127, 0], [5, -5, 127]])
NAMES = dict(X='reset', R='read_sample', S='sample', W='lookup', D='decide', L='load')


def rotate(bits, t):
    i = t % len(bits)
    return bits[i:] + bits[:i]


def run(read, reply, resets=(), config=DEMO, job=DIFFERENT, offset=0, exe=EXE):
    mask, delay, g1, g2, mode = config
    options = ('--start-mask', str(mask), '--decision-delay', str(delay),
               '--lookup-gaps', f'{g1},{g2}', '--register-read', str(int(mode == 2)),
               '--read-bypass', str(int(mode != 0)), '--read-ready', rotate(read, offset),
               '--write-ready', rotate('001', offset), '--commit-ready', rotate('01', offset))
    if resets:
        options += ('--launch-resets', ','.join(map(str, resets)))
    original = SMALL if job == DIFFERENT else ([[0]*len(job[1]) for _ in job[0]], job[1])
    return execute(old=original, new=job, reset=0, mask=rotate(reply, offset),
                   pattern=','.join(map(str, rotate((1, 1, 5), offset))),
                   extra=options, watch=3, tap=False, exe=exe)


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def predict(read, reply, resets, config=DEMO):
    """Use absolute time for both pins, elapsed time for the gate."""
    state, edge = INITIAL, reference(config)
    stop = max((0, *resets)) + 86 + len(read)
    for clock in range(stop):
        r, s = int(read[clock % len(read)]), int(reply[clock % len(reply)])
        reset = clock == 0 or clock in resets
        action, state = edge(state, 4*reset + 2*r + s)
        yield action, r, s
        if action == 'L' and r:
            return
    raise ValueError('no acceptance in bounded launch window')


def audit_prefix(result, read, reply, resets, config):
    first = held = None
    trace = result['trace']
    generation = 0
    for t, (action, r, s) in enumerate(predict(read, reply, resets, config)):
        row = trace[t]
        load = action == 'L'
        if action == 'X':
            first = held = None
        want = (t, generation, NAMES[action.upper()], load, bool(load and r),
                r if action in 'Rsd' else None, s if action in 'Ss' else None)
        got = tuple(row.get(k) for k in ('cycle', 'generation', 'phase', 'valid',
                                         'ready', 'sample_read', 'sample_ready'))
        require(want == got, ('prefix', t, want, got))
        require(row['visible'] == -1 and not row['pending'] and
                'grants' not in row and 'response' not in row, ('early activity', t))
        if action == 'X':
            generation += 1
        if not load:
            require(row['panel'] == '-' and not row['data'], ('idle data', t))
            continue
        payload = (row['panel'], row['target'], row['offset'], row['data'])
        if first is None:
            first, held = t, payload
        require(payload == held and payload[:3] == ('A', 0, 0), ('held payload', t))
        if r:
            require(generation == len(resets)+1, ('late reset', resets))
            return first, t
    raise AssertionError('no accepted load')


def audit_suffix(result, fresh, resets, job, *, discarded=0):
    """Normalize only timestamps and generation IDs. Compare every remaining field."""
    offset, delta = resets[-1], len(resets)
    rows, base = result['trace'][offset+1:], fresh['trace'][1:]
    require(len(rows) == len(base), ('length', len(rows), len(base)))
    for row, ref in zip(rows, base):
        expected = dict(ref, cycle=ref['cycle']+offset, generation=ref['generation']+delta)
        if ref['visible'] >= 0:
            expected['visible'] += delta
        if 'response' in ref:
            packet = ref['response']
            expected['response'] = dict(packet, issued=packet['issued']+offset)
        require(row == expected, ('suffix', row['cycle'], row, expected))
    before = result['trace'][:offset]
    extra = sum(e['valid'] and not e['ready'] for e in before)
    stats = fresh['stats']
    require(result['stats'] == dict(stats, cycles=stats['cycles']+offset,
                                    read_bytes=stats['read_bytes']+discarded,
                                    resets=1+delta, blocked=stats['blocked']+extra), 'accounting')
    tx = fresh['transaction']
    require(result['transaction'] == dict(tx, generation=1+delta, commit_ready=rotate(tx['commit_ready'], -offset),
                                         commit_cycle=tx['commit_cycle']+offset), 'publication')
    require(result['c'] == fresh['c'] == matmul(*job), 'matrix')
    require(result['input_watch'] == fresh['input_watch'] and
            result['input_watch']['bad_lanes'] == 0, 'operand check')
    samples = [[t+offset, gen+delta, *rest] for t, gen, *rest in fresh['flight']['samples']]
    require(result['flight']['samples'] == samples, 'mesh samples')


def verify(read, reply, resets, config=DEMO, job=DIFFERENT, exe=EXE, baseline=None):
    result = run(read, reply, resets, config, job, exe=exe)
    require(result['launch_resets'] == list(resets) and result['reset_at'] == 0, 'reset list')
    timing = audit_prefix(result, read, reply, resets, config)
    fresh = run(read, reply, (), config, job, resets[-1], baseline or exe)
    audit_suffix(result, fresh, resets, job)
    return timing, result


def actions(result):
    codes = {'reset':'X', 'read_sample':'R', 'sample':'S', 'lookup':'W',
             'decide':'D', 'stall':'-', 'mac':'M'}
    def code(row):
        if row['valid']:
            key = {'load':'L', 'store':'B', 'commit':'C'}[row['phase']]
            return key if row['ready'] else key.lower()
        return codes[row['phase']]
    return ''.join(map(code, result['trace']))


def sweep(exe=EXE, records=None):
    counts = Counter()
    for read, reply in product(('10','01'), ('00101','11000','10001','01111')):
        plain = run(read, reply, exe=exe)
        base = audit_prefix(plain, read, reply, (), DEMO)
        for t in range(1, base[1]+1):
            timing, result = verify(read, reply, (t,), exe=exe)
            if records is not None:
                records.append(dict(read=read, reply=reply, reset=t, actual=actions(result),
                                    baseline=actions(plain)))
            counts['cases'] += 1
            counts['incorrect without rotation'] += timing != tuple(x+t for x in base)
            counts['after blocked offer'] += t > base[0]
            if (read, reply, t) == ('10', '00101', 6):
                print('Reset at 6, first offer and acceptance', timing,
                      'commit', result['transaction']['commit_cycle'], 'C', result['c'])
    print(dict(counts))
    return counts


def extended(exe=EXE):
    coverage = Counter()
    for m, mode, read in product(masks(), range(3), ('10','01')):
        config = (m, 2, 1, 2, mode)
        reply = '00101'
        prefix = list(predict(read, reply, (), config))
        for t in range(1, len(prefix)):
            # Force two more consecutive resets after the interruption.
            verify(read, reply, (t, t+1, t+2), config, SIGNED, exe)
            coverage[NAMES[prefix[t][0].upper()]] += 1
    print(sum(coverage.values()), 'three-reset cases by interrupted action', dict(coverage))
    return coverage


def irregular(exe=EXE, baseline=None):
    """Mix gaps and sparse read patterns. Stop every retry before its first transfer."""
    rng = Random(237)
    choices = list(masks())
    for i in range(512):
        mode = i % 3
        config = (rng.choice(choices), rng.randrange(int(mode != 0), 65),
                  rng.randrange(9), rng.randrange(9), mode)
        read = rng.choice(('10', '01') if mode else ('1', '000000001', '10010'))
        reply = rng.choice(('1', '10010', '0000001', '1011101'))
        job = SIGNED if i % 2 else DIFFERENT
        resets = []
        for _ in range(1 + i % 6):
            last = resets[-1] if resets else 0
            finish = len(list(predict(read, reply, resets, config))) - 1
            resets.append(rng.randint(last+1, finish))
        try:
            verify(read, reply, resets, config, job, exe, baseline)
        except AssertionError as error:
            raise AssertionError((i, config, read, reply, resets, str(error))) from error
    print('512 irregular restart histories matched', baseline or exe)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extended', action='store_true')
    parser.add_argument('--exe', default=EXE)
    parser.add_argument('--check-demo', action='store_true')
    parser.add_argument('--baseline', help='optional flight binary for fresh runs in the irregular sweep')
    args = parser.parse_args()
    if args.baseline and not args.extended:
        parser.error('--baseline requires --extended')
    records = []
    sweep(args.exe, records)
    if args.check_demo:
        page = (Path(__file__).resolve().parents[1] / 'launch-restart.html').read_text()
        embedded = page.split('id="records">', 1)[1].split('</script>', 1)[0]
        require(json.loads(embedded) == records, 'stale demo traces')
    if args.extended:
        extended(args.exe)
        irregular(args.exe, args.baseline)
