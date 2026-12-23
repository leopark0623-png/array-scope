"""Measure the value of observing returns after the last request."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from examples.history_study import extra_job, apply, csv_text, outcome, words, STRESS
from verify.edges import require
from verify.phase_filter import partitions, observe_job
from verify.pause import search

PHASES = tuple(map(''.join, product('124', repeat=3)))
JOBS = tuple(map(extra_job, PHASES))


def names(mask):
    return [p for i, p in enumerate(PHASES) if mask & (1 << i)]


@lru_cache(None)
def bounds():
    return [search(job, 24, 24) for job in JOBS]


def safe_mask():
    return sum(1 << i for i, b in enumerate(bounds()) if max(b.histogram) <= 0)


def brute(bits):
    """Independent grouping by complete prefixes, without merging queue states."""
    records, early, late = [], defaultdict(int), defaultdict(int)
    for i, job in enumerate(JOBS):
        events, cycles = observe_job(apply(job, bits))
        stop = max(k for k, (issue, _) in enumerate(events) if issue >= 0)
        prefix = events[:stop+1]
        early[prefix] |= 1 << i
        late[events] |= 1 << i
        records.append((prefix, events, cycles))
    return [(early[p], late[e], c) for p, e, c in records]


def batch(binary, cases):
    raw = ''.join(' '.join(row)+'\n' for row in cases)
    lines = subprocess.check_output([binary.with_name('phase-filter')], input=raw,
                                    text=True, timeout=90).splitlines()
    require(len(lines) == len(cases), 'missing filter outputs')
    return [tuple(map(int, line.split())) for line in lines]


def check(row, expected, target, trusted=True):
    last, full, training = expected
    base, delayed = target
    good = safe_mask()
    a, b = [delayed if trusted and not mask & ~good else base for mask in (last, full)]
    require(row == (last, full, training, base, a, b, good), 'filter or cycle mismatch')


def audit(binary, width=8):
    require(type(width) is int and 1 <= width <= 12, 'bad direct sweep')
    panel = words(width)
    pairs = Counter()
    scores = [Counter(), Counter()]
    for start in range(0, len(panel), 64):
        cases = [(p, w, p, w[::-1], '1') for w in panel[start:start+64] for p in PHASES]
        rows = iter(batch(binary, cases))
        for bits in panel[start:start+64]:
            for p, expected in zip(PHASES, brute(bits), strict=True):
                row = next(rows)
                target = [outcome(p, bits[::-1], pause)[1] for pause in (False, True)]
                check(row, expected, target)
                pairs[expected[:2]] += 1
                for i in range(2):
                    scores[i][row[4+i]-row[3]] += 1
    counts, _ = partitions(JOBS, width)
    require(pairs == Counter({k: v*k[1].bit_count() for k, v in counts.items()}),
            'class weights differ')
    require(all(max(s) <= 0 for s in scores), 'stable phase loss')
    return scores


def paired(counts, length=24):
    """Cartesian product of prior and target READY words at the same phase."""
    size = 1 << length
    good = safe_mask()
    for i, phase in enumerate(PHASES):
        b = bounds()[i] if length == 24 else search(JOBS[i], length, length)
        gains = sum(n for d, n in b.histogram.items() if d < 0)
        saved = -sum(d*n for d, n in b.histogram.items())
        baseline = 2*size*sum(a*n for (a, _), n in b.joint.items())
        enabled = [sum(n for masks, n in counts.items()
                       if masks[1] & (1 << i) and not masks[k] & ~good) for k in (0, 1)]
        require(0 <= enabled[0] <= enabled[1] <= size, 'bad coverage')
        require(not enabled[1] or max(b.histogram) <= 0, 'unsafe enable')
        yield [phase, size, max(b.histogram), *enabled, size*size, baseline,
               *[n*gains for n in enabled], *[n*saved for n in enabled]]


def certificates(binary, counts, samples):
    rows = []
    for (last, full), count in sorted(counts.items()):
        bits = samples[last, full]
        traces = brute(bits)
        cases = [(p, bits, p, bounds()[i].witnesses[max(bounds()[i].histogram)], '1')
                 for i, p in enumerate(PHASES) if full & (1 << i)]
        for case, result in zip(cases, batch(binary, cases), strict=True):
            p, _, _, target, _ = case
            expected = traces[PHASES.index(p)]
            require(expected[:2] == (last, full), 'bad certificate')
            check(result, expected, [outcome(p, target, flag)[1] for flag in (False, True)])
        rows.append(['|'.join(names(last)), '|'.join(names(full)), count, bits])
    return rows


def outputs(binary):
    counts, samples = partitions(JOBS, 24)
    rows = list(paired(counts))
    certs = certificates(binary, counts, samples)
    scores = audit(binary)
    yield 'filter_classes.csv', csv_text('at_last after_tail words_per_member witness', certs)
    yield 'filter_cost.csv', csv_text(
        'phase histories worst enabled_last enabled_full pairs baseline_cycles '
        'faster_last faster_full saved_last saved_full', rows)
    yield 'filter_direct.csv', csv_text('tap delta pairs', [
        [label, d, n] for label, score in zip(('last', 'full'), scores, strict=True)
        for d, n in sorted(score.items())])
    data = dict(phases=list(PHASES), safe=names(safe_mask()), stress=STRESS,
                examples=[[a, b, mask] for a, b, _, mask in certs])
    template = (HERE/'filter.template').read_text()
    yield '../filter.html', template.replace('@DATA@', json.dumps(data, separators=(',', ':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true')
    group.add_argument('--audit', action='store_true')
    args = parser.parse_args()
    exe = ROOT/'build/arrayscope'
    if args.audit:
        print(audit(exe, 12))
    else:
        for name, text in outputs(exe):
            if args.check:
                require((HERE/name).read_bytes() == text.encode(), name+' differs')
                print('Verified', name)
            else:
                (HERE/name).write_bytes(text.encode())
