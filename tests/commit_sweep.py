"""Select a 4-of-32 publication mask on a fixed workload set, then replay it."""
from itertools import combinations
from pathlib import Path
import subprocess

from pin_reference import OutputCalendar, calendar
from test_model import encode, matmul
from commit_schedule import project, spacing, witness

PROBE = Path(__file__).resolve().parents[1]/'build'/'commit-batch'
BASE = (2, 10, 18, 26)
GAPS = (*range(1, 33), 64)


def mask(slots):
    if (len(slots) != 4 or len(set(slots)) != 4
            or any(type(i) is not int or not 0 <= i < 32 for i in slots)):
        raise ValueError('need four distinct slots in [0,31]')
    return ''.join('1' if i in slots else '0' for i in range(32))


def fixtures():
    for gap in GAPS:
        job = witness(gap)
        for shift in (0, 1):
            yield gap, dict(job, reader_start=job['reader_start']+shift)


def holdout():
    # Fixed before fitting. Rotate the store opportunities, change reader
    # phase and cadence, then replace the final 1x1 by 1x3 multiply.
    for gap in GAPS:
        job = witness(gap)
        yield dict(job, reader_start=job['reader_start']+2, reader_ready='0101',
                   write=job['write'][1:]+'1',
                   replacement=([[-128,2],[3,7]], [[127,0,-128],[1,-1,2]]))


def shifted(jobs):
    """Post-selection stress test. Move only the operand grant by one clock."""
    return [dict(j, read='0'+j['read'][:-1]) for j in jobs]


def compile_case(gap, job):
    """Factor a fixed witness by the two publication boundaries.

    Four distinct slots leave at most 28 consecutive closed clocks.
    The reader must stay entirely within job two for every possible
    first publication. Reject the shortcut if that premise changes.
    """
    cfg = dict(job, commit='1')
    first = calendar(cfg, 0)
    a = first[3][-1]['cycle']
    if job['reader_start'] <= a+28:
        raise ValueError('reader can overlap first publication')
    middle = []
    third = {}
    for p in range(a, a+29):
        service = OutputCalendar(cfg, first)
        events = calendar(dict(cfg, replacement=cfg['update']), p+1, service)[3]
        b = events[-1]['cycle']
        release = service.release()
        if release >= b:
            raise ValueError('reader can overlap second publication')
        middle.append((b, release))
        for q in range(b, b+29):
            if q not in third:
                # Force a publication at q, then use the fixture's exact
                # final-job service model to obtain its earliest commit.
                third[q] = project(gap, q-2, '1')[-1]
    return a, middle, third


def predict(cases, slots):
    bits = mask(slots)*2
    delay = [bits.index('1', i)-i for i in range(32)]
    for a, middle, third in cases:
        wait = delay[a%32]
        b, release = middle[wait]
        q = b+delay[b%32]
        c = third[q]
        yield a+wait, q, c+delay[c%32], release, 0


def select(cases):
    baseline = [r[2] for r in predict(cases, BASE)]
    best = {}
    feasible = {0:0, 1:0, None:0}
    for slots in combinations(range(32), 4):
        times = [r[2] for r in predict(cases, slots)]
        worst = max(t-b for t,b in zip(times, baseline))
        score = sum(times), worst, spacing(mask(slots)), slots
        for cap in feasible:
            if cap is None or worst <= cap:
                feasible[cap] += 1
                best[cap] = min(best.get(cap, score), score)
    return best, feasible


def batch(jobs, slots):
    """Run C++ directly and verify every published and delivered word."""
    return probe([(job, slots) for job in jobs])


def probe(pairs, *, edges=False):
    blocks = [str(len(pairs))+'\n']
    expected = []
    for j, slots in pairs:
        blocks.append(f"{j['read']} {j['write']} {j['reader_ready']} {j['reader_start']} {mask(slots)}\n")
        inputs = [(j['a'],j['b']), j['update'], j['replacement']]
        blocks.extend(encode(*pair) for pair in inputs)
        expected.append([v for pair in inputs+inputs[:1] for row in matmul(*pair) for v in row])
    fields = 11 if edges else 5
    command = [PROBE, '--edges'] if edges else [PROBE]
    lines = subprocess.check_output(command, input=''.join(blocks), text=True).splitlines()
    if len(lines) != len(pairs):
        raise AssertionError('incomplete batch')
    result = []
    for i,(line, words) in enumerate(zip(lines, expected)):
        row = list(map(int, line.split()))
        if row[4] != 0 or row[fields:] != words or row[3] >= row[2]:
            raise AssertionError((pairs[i][1], i, row))
        result.append(tuple(row[:fields]))
    return result


def delta(base, other):
    diff = [r[2]-b[2] for b,r in zip(base, other)]
    return (sum(diff), max(diff), sum(x<0 for x in diff), diff.count(0), sum(x>0 for x in diff))


if __name__ == '__main__':
    samples = list(fixtures())
    cases = [compile_case(g, j) for g,j in samples]
    best, counts = select(cases)
    print('cap, feasible, (sum of final clocks, worst change, largest gap, slots)')
    for k in counts:
        print(k, counts[k], best[k])
    for title, jobs in [('fit', [j for _,j in samples]), ('holdout', list(holdout())),
                        ('read +1', shifted([j for _,j in samples]))]:
        base = batch(jobs, BASE)
        print(title, sum(r[2] for r in base), 'baseline, (total change, worst change, faster, tied, slower)')
        for slots in sorted({r[-1] for r in best.values()}):
            result = batch(jobs, slots)
            if title == 'fit' and result != list(predict(cases, slots)):
                raise AssertionError('calendar disagreement')
            print(slots, delta(base, result))
