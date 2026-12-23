"""Charge useful training jobs and compare fresh and repeating READY words."""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.epoch_plot import render
from examples.filter_study import (PHASES, JOBS, bounds, brute, csv_text,
                                   names, outcome, partitions, safe_mask, words)
from verify.edges import require
from verify.epoch import Profile, closure, correlated, costs, decision, distribution

ALL = (1 << len(PHASES))-1


def useful_mask():
    return sum(1 << i for i, b in enumerate(bounds())
               if max(b.histogram) == 0 and min(b.histogram) < 0)


@lru_cache(None)
def study():
    counts, witnesses = partitions(JOBS, 24)
    useful, safe = useful_mask(), safe_mask()
    classes = Counter()
    samples = {}
    for key, count in counts.items():
        mask = key[1]
        classes[mask] += count
        samples[mask] = witnesses[key]
    edges = closure(classes, useful, safe)
    profiles, rows = [], []
    size = 1 << 24
    for i, bound in enumerate(bounds()):
        bit = 1 << i
        mixed = [m for m in classes if m & bit and decision(m, useful, safe) == 'O']
        unresolved = sum(classes[m] for m in mixed)
        base = sum(x*n for (x, _), n in bound.joint.items())
        saved = repeat = 0
        rival = ''
        if useful & bit:
            # For these four phases, one losing rival occurs in every
            # inconclusive class. Check this property before using it.
            common = ALL & ~safe
            for m in mixed:
                common &= m
            require(common and mixed, 'no common losing rival')
            j = common.bit_length()-1
            rival = PHASES[j]
            joint = correlated(JOBS[i], JOBS[j], 24)
            require(sum(n for (same, _), n in joint.items() if same) == unresolved,
                    'mixed count mismatch')
            require({d: joint[True, -d] + joint[False, -d] for d in bound.histogram}
                    == bound.histogram, 'gain marginal mismatch')
            saved = sum(-d*n for d, n in bound.histogram.items())
            repeat = sum(g*n for (same, g), n in joint.items() if not same)
        profiles.append(Profile(*(Fraction(x, size) for x in (unresolved, saved, repeat, base))))
        rows.append([PHASES[i], size, unresolved, rival, saved, repeat, base])
    return profiles, rows, edges, samples


@lru_cache(maxsize=4096)
def evidence(word):
    return brute(word)


def reference(stream):
    # Keep all 27 bits between jobs. The controller under test keeps three states.
    belief = ALL
    result = []
    for keep, enable, phase, word in stream:
        if not keep:
            belief = ALL
        action = decision(belief, useful_mask(), safe_mask())
        if action == 'O' and not enable:
            action = 'B'
        sample = 0
        if action == 'O':
            sample = evidence(word)[PHASES.index(phase)][1]
            belief &= sample
            require(belief, 'contradictory observations')
        base = outcome(phase, word, False)[1]
        actual = outcome(phase, word, True)[1] if action == 'P' else base
        result.append((action, sample, base, actual))
    return result


def replay(binary, streams):
    raw = ''.join(' '.join(f'{int(k)} {int(e)} {p} {w}' for k,e,p,w in s)+'\n'
                  for s in streams)
    lines = subprocess.check_output([binary.with_name('epoch')], input=raw, text=True,
                                    timeout=120).splitlines()
    for stream, line in zip(streams, lines, strict=True):
        fields = line.split()
        require(len(fields) == 4*len(stream), 'missing epoch output')
        rows = [(fields[i], *map(int, fields[i+1:i+4])) for i in range(0, len(fields), 4)]
        expected = reference(stream)
        for t, (a, b) in enumerate(zip(rows, expected, strict=True)):
            require(a == b, f'job {t}, prefix {stream[:t+1]}, got {a}, expected {b}')
        yield rows


def certificates(binary):
    _, _, edges, samples = study()
    streams = []
    for old, mask, new, _ in edges:
        # Every reachable noninitial intersection here is itself a single
        # observation class. Use that witness to reach the source state.
        phase = names(new)[0]
        history = [] if old == ALL else [samples[old]]
        history += [samples[mask], '1']
        streams.append([(i > 0, i+1 < len(history), phase, w)
                        for i, w in enumerate(history)])
    for rows, edge in zip(replay(binary, streams), edges, strict=True):
        action = edge[-1]
        require(rows[-1][0] == ('P' if action == 'P' else 'B'), 'wrong final decision')
        require(all(y <= x for _, _, x, y in rows), 'slowdown in certificate')


def panel(binary, width=8, n=16):
    require(type(width) is int and 1 <= width <= 10 and type(n) is int and 2 <= n <= 32,
            'bad panel size')
    table = words(width)
    for repeat in (False, True):
        for budget in sorted({1, min(2, n-1), n-1}):
            totals = Counter()
            for phase in PHASES:
                streams = [[(t > 0, t < budget, phase,
                             table[(i + (0 if repeat else 73*t)) % len(table)])
                            for t in range(n)] for i in range(len(table))]
                for rows in replay(binary, streams):
                    require(all(y <= x for _, _, x, y in rows), 'stable phase loss')
                    reads = sum(a == 'O' for a, *_ in rows)
                    gain = sum(x-y for _, _, x, y in rows)
                    totals['observed'] += reads
                    totals['saved'] += gain
                    totals['costly'] += gain < reads
                    totals['faster'] += gain > reads
                    totals['baseline'] += sum(x for _, _, x, _ in rows)
            yield ['repeat' if repeat else 'step73', width, n, budget, len(PHASES)*len(table),
                   totals['baseline'], totals['observed'], totals['saved'],
                   totals['saved']-totals['observed'], totals['faster'], totals['costly']]


def sweep(profiles):
    avg = lambda key: sum(getattr(p, key) for p in profiles)/len(profiles)
    for repeat in (False, True):
        for n in range(1, 33):
            for k in sorted({0, min(1, n-1), min(2, n-1), n-1}):
                saved, reads = costs(profiles, n, k, repeat)
                values = [avg('baseline')*n, avg('gain')*n, reads, saved, saved-reads]
                yield ['repeat' if repeat else 'fresh', n, k,
                       *(f'{float(v):.9f}' for v in values)]


def budget_rows(profiles, n):
    for k in range(n):
        net = []
        for repeat in (False, True):
            gain, count = costs(profiles, n, k, repeat)
            net.append(gain-count)
        yield k, *net, min(net)


def risk(profiles, rows, n=16):
    joints = []
    for i, (_, size, mixed, rival, *_) in enumerate(rows):
        if rival:
            joints.append(correlated(JOBS[i], JOBS[PHASES.index(rival)], 24))
        else:
            joints.append(Counter({(True, 0): mixed, (False, 0): size-mixed}))
    for repeat in (False, True):
        for k in (1, 2, n-1):
            hist = Counter()
            for joint in joints:
                hist.update(distribution(joint, n, k, repeat))
            count = sum(hist.values())
            gain, fee = costs(profiles, n, k, repeat)
            require(Fraction(sum(x*w for x, w in hist.items()), count) == gain-fee,
                    'net cost and distribution disagree')
            slower = sum(w for x, w in hist.items() if x < 0)
            faster = count-slower-hist[0]
            yield ['repeat' if repeat else 'fresh', n, k, min(hist), max(hist),
                   *(f'{w/count:.9f}' for w in (slower, hist[0], faster))]


def outputs(binary):
    profiles, rows, _, _ = study()
    certificates(binary)
    yield 'epoch_phases.csv', csv_text(
        'phase words mixed rival oracle_saved repeat_enabled_saved baseline', rows)
    yield 'epoch_cost.csv', csv_text(
        'ready jobs budget baseline phase_known_saved observed saved net_one_clock', sweep(profiles))
    yield 'epoch_budget.csv', csv_text('budget fresh repeat lower', (
        [k, *(f'{float(x):.9f}' for x in values)]
        for k, *values in budget_rows(profiles, 16)))
    risks = list(risk(profiles, rows))
    yield 'epoch_risk.csv', csv_text('ready jobs budget minimum maximum slower tie faster',
                                       risks)
    yield "epoch.svg", render(list(budget_rows(profiles, 16)), risks)
    yield 'epoch_direct.csv', csv_text(
        'ready bits jobs budget intervals baseline observed saved net_one_clock faster slower',
        panel(binary))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for name, value in outputs(ROOT/'build/arrayscope'):
        path = ROOT/'examples'/name
        if args.check:
            require(path.read_bytes() == value.encode(), name+' differs')
            print('Verified', name)
        else:
            path.write_bytes(value.encode())
