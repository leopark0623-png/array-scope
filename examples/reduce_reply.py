"""Bounded shape and reset search for a masked stale-reply counterexample."""
from collections import Counter
import csv
from dataclasses import dataclass, replace
from io import StringIO
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.reused_reply import mutant, stimulus
from verify.edges import require
from verify.watch import Case, check, predict
from verify.witness import diagnose, origins, restore

WATCH = ROOT / 'build/watch'
SEED = stimulus(0)


@dataclass(frozen=True)
class Trial:
    case: Case
    row: int
    q: int
    col: int
    drop: int
    offers: tuple
    exact: bool

    def controls(self):
        """Crop the masked seed and vary one B entry in the final job."""
        m, k, n = self.case.shape
        a, b, d = SEED.shape
        blocks = []
        for data in SEED.data:
            left = [data[i*b+j] for i in range(m) for j in range(k)]
            right = [data[a*b+i*d+j] for i in range(k) for j in range(n)]
            blocks.append(tuple(left+right))
        pos = m*k+self.q*n+self.col
        for scale in (0, 1):
            last = blocks[2][:pos]+(scale,)+blocks[2][pos+1:]
            yield replace(self.case, data=(*blocks[:2], last))


def reference(c):
    try:
        lines = list(predict(c))
    except ValueError as error:
        if str(error) == 'reset after publication':
            return 'late_reset'
        raise
    return lines


def screen(c, target, lines):
    """The first drop must arm a direct reuse in the last job."""
    if lines[-1] == 'unproven':
        return 'unproven'
    require(lines[-1].startswith('end '), 'unexpected termination')
    wire = target['wire']
    prefix = 'drop '+' '.join(map(str, wire))+' '
    drop = next((i for i, line in enumerate(lines) if line.startswith(prefix)), None)
    if drop is None:
        return 'no_drop'
    info = list(origins(c, lines))
    t, job, old = info[drop]
    if old['job'] != 1 or job != 2 or not old['issued'] < c.second < t:
        return 'other_job'
    offers = []
    for i in range(drop+1, len(lines)):
        _, _, live = info[i]
        if not live or live['wire'] != wire:
            continue
        op = lines[i].split()[0]
        if op in ('old', 'drop'):
            return 'other_job'
        if op not in ('take', 'hold'):
            continue
        offers.append(i)
        if op == 'take':
            break
    else:
        return 'no_take'
    require(live['job'] == 2 and live['previous_id'] == old['issued']
            and all(info[p][2] == live for p in offers), 'broken ID chain')
    lane = live['lanes'][0]
    if lane != old['lanes'][0] or lane['matrix'] != 'A':
        return 'other_operand'
    # One active column makes the entire output delta a single scalar.
    if live['extent'][1] != 1:
        return 'wide_tile'
    exact = lane == target['lanes'][0] and live['tile'] == target['tile']
    return Trial(c, lane['row'], lane['col'], live['tile'][1], drop, tuple(offers), exact)


def batch(binary, cases):
    raw = subprocess.check_output([binary], input=''.join(c.line() for c in cases),
                                  text=True, timeout=60)
    runs, lines = [], []
    for line in raw.splitlines():
        lines.append(line)
        if line.startswith('end ') or line == 'unproven':
            runs.append(lines)
            lines = []
    require(not lines and len(runs) == len(cases), 'incomplete batch')
    return runs


def audit(trial, c, scale, clean, fault):
    """Build the full expected fault trace from clean packets and one dot-product term."""
    check(c, clean)
    m, k, n = c.shape
    old = int(clean[trial.drop].split()[5])
    new = int(clean[trial.offers[-1]].split()[5])
    require(old != new and old == c.data[1][trial.row*k+trial.q]
            and new == c.data[2][trial.row*k+trial.q]
            and c.data[2][m*k+trial.q*n+trial.col] == scale, 'operand mismatch')
    want = clean.copy()
    for i in trial.offers:
        fields = clean[i].split()
        require(int(fields[5]) == new, 'unstable offer')
        fields[5] = str(old)
        want[i] = ' '.join(fields)
    end = clean[-1].split()
    pos = 2+trial.row*n+trial.col
    end[pos] = str(int(end[pos])+(old-new)*scale)
    want[-1] = ' '.join(end)
    require(fault == want, 'unexpected fault trace or product')


def search(target):
    m, k, n = SEED.shape
    counts, trials = {}, []
    for shape in product(range(1, m+1), range(2, k+1), range(1, n+1)):
        cost = 3*shape[1]*(shape[0]+shape[2])
        row = counts.setdefault(cost, Counter())
        refs = {}
        for first in range(SEED.first+1):
            for second in range(first+1, SEED.second+1):
                c = replace(SEED, data=(), shape=shape, first=first, second=second)
                ref = reference(c)
                if ref == 'late_reset':
                    row[ref] += 1
                else:
                    refs[c] = ref
        # Check even the schedules we will discard. Only late resets are
        # outside the probe contract. One shape per batch bounds memory.
        for c, lines in zip(refs, batch(WATCH, refs), strict=True):
            require(lines == refs[c], 'schedule disagreement '+c.line())
            result = screen(c, target, lines)
            if isinstance(result, Trial):
                trials.append(result)
                row['exact' if result.exact else 'retargeted'] += 1
            else:
                row[result] += 1
    return counts, trials


def table(rows):
    out = StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerows(rows)
    return out.getvalue()


def chart(runs):
    """Separate the prefix to the first fault from the remaining clocks."""
    ink, muted, teal, pale = '#132e45', '#486279', '#006d68', '#adcfce'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 426" '
           'width="960" height="426" font-family="DejaVu Sans,sans-serif">',
           '<title>ArrayScope simulated counterexample lengths</title>',
           '<rect width="960" height="426" fill="#f5f9fc"/>']

    def label(x, y, value, size=16, color=ink, bold=False):
        weight = 700 if bold else 400
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}">{value}</text>')

    label(32, 36, 'ARRAYSCOPE    /    SYNTHETIC INT8 REPLAY', 15, teal, True)
    label(32, 78, 'How much trace can we remove?', 32, ink, True)
    label(32, 115, 'Input per replay', 16, muted)
    label(256, 115, 'Clocks before first mismatch', 16, teal, True)
    label(529, 115, '+   remaining clocks', 16, muted)
    label(829, 115, 'Records', 16, muted)
    scale = 480 / int(runs[0][2][-1].split()[1])
    for i, (name, c, lines, first) in enumerate(runs):
        y = 163+78*i
        total = int(lines[-1].split()[1])
        edge = first['edge']
        label(32, y, name, 19, ink, True)
        shape = ' × '.join(map(str, c.shape))
        label(32, y+24, f'{shape}   /   {3*len(c.data[0])} B', 15, muted)
        for start, end, color in [(0, edge, teal), (edge, total, pale)]:
            svg.append(f'<rect x="{256+scale*start:.2f}" y="{y-15}" '
                       f'width="{scale*(end-start):.2f}" height="26" fill="{color}"/>')
        label(266, y+4, edge, 16, 'white', True)
        label(266+int(scale*total), y+5, total, 18, ink, True)
        label(829, y+5, len(lines), 19, ink, True)
    label(32, 397, 'The shorter traces run smaller workloads. The bars measure simulated replay length.',
          16, muted)
    return '\n'.join([*svg, '</svg>', ''])


def outputs(binary):
    seed_doc = json.loads((ROOT/'examples/cancelled.json').read_text())
    require(restore(seed_doc, WATCH) == batch(binary, [SEED])[0], 'seed drift')
    target = seed_doc['first']['reference_request']
    counts, trials = search(target)
    keys = 'late_reset unproven no_drop other_job no_take other_operand wide_tile exact retargeted'.split()
    require(all(set(row) <= set(keys) for row in counts.values()), 'unknown outcome')
    yield 'reply_search.csv', table([['input_bytes', *keys]]+[
        [cost, *(row[k] for k in keys)] for cost, row in sorted(counts.items())])
    totals = sum(counts.values(), Counter())
    print(sum(totals.values()), 'schedules', dict(totals), file=sys.stderr)
    cases = [c for trial in trials for c in trial.controls()]
    clean, fault = batch(WATCH, cases), batch(binary, cases)
    winners = {}
    for j, trial in enumerate(trials):
        h = 2*j
        for i in (h, h+1):
            audit(trial, cases[i], i-h, clean[i], fault[i])
        c = cases[h]
        require(clean[h][-1].split()[1] == clean[h+1][-1].split()[1], 'timing drift')
        score = (3*len(c.data[0]), int(clean[h][-1].split()[1]), len(clean[h]),
                 *c.shape, c.first, c.second)
        for mode in (('crop', 'flex') if trial.exact else ('flex',)):
            if mode not in winners or score < winners[mode][0]:
                winners[mode] = score, h
    require(set(winners) == {'crop', 'flex'}, 'missing reduction')
    runs = [('Original', SEED, reference(SEED), seed_doc['first'])]
    for mode, (score, h) in sorted(winners.items()):
        print(mode, score, file=sys.stderr)
        for i, label in ((h, 'masked'), (h+1, 'exposed')):
            doc = diagnose(cases[i], fault[i])
            require(restore(doc, WATCH) == fault[i], 'replay drift')
            if i == h:
                name = 'Fixed coordinate' if mode == 'crop' else 'Moved multiplier'
                runs.append((name, cases[i], clean[i], doc['first']))
            print(label, clean[i][-1], fault[i][-1], file=sys.stderr)
            yield f'reply_{mode}_{label}.json', json.dumps(doc, indent=2)+'\n'
    yield 'reply_lengths.svg', chart(runs)


if __name__ == '__main__':
    require(sys.argv[1:] in (['--check'], ['--write']), 'use --check or --write')
    with TemporaryDirectory() as tmp:
        files = dict(outputs(mutant(Path(tmp))))
    for name, data in files.items():
        path = ROOT/'examples'/name
        if sys.argv[1] == '--check':
            require(path.read_bytes() == data.encode(), 'stale '+name)
        else:
            path.write_bytes(data.encode())
