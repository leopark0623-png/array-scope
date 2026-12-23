"""Replay raw response signals through normal service and protected rejection."""
import argparse
from collections import Counter
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.hold_study import build
from examples.shape_study import BASE
from verify.edges import require
from verify.hold import audit, frames
from verify.ingress import compare, crosscheck, decode, rejected
from verify.watch import Case
from verify.witness import parse

HERE = ROOT/'examples'
WATCH = ROOT/'build/watch'


def seed(name):
    return parse(json.loads((HERE/(name+'.json')).read_text())['stimulus'])


def capture(binary, c, mode='clean'):
    return subprocess.run([binary, '--ingress'], input=c.line(), capture_output=True,
                          text=True, timeout=30, env=dict(os.environ, HOLD_MODE=mode))


def clean(binary, c):
    result = capture(binary, c)
    require(result.returncode == 0, result.stderr[-200:])
    raw, events = result.stderr.splitlines(), result.stdout.splitlines()
    compare(c, raw, events)
    return raw, events


def corrupt_log(c, raw, events):
    # Alter one decoded event at a time. Keep the raw channel and every
    # delimiter unchanged. The schedule predictor is excluded from both scores.
    flip = {'hold':'take', 'old':'drop', 'hold-copy':'discard'}
    flip.update({v:k for k, v in flip.items()})
    counts = Counter()
    t = 0
    for i, line in enumerate(events):
        op, _, words = line.partition(' ')
        if op in ('tick', 'reset', 'tail'):
            t += 1
        if op not in flip:
            continue
        for signal, change in [('VALID', []), ('READY event', [flip[op]+' '+words])]:
            edited = events[:i]+change+events[i+1:]
            if audit(edited)['first']:
                counts['events '+signal] += 1
            try:
                crosscheck(c, raw, edited)
            except ValueError as error:
                require(str(error) == f'{signal} at edge {t}', str(error))
                counts['raw '+signal] += 1
            else:
                raise ValueError(f'missed {signal} at edge {t}')
    require(counts == {'events VALID':7, 'events READY event':19,
                       'raw VALID':26, 'raw READY event':26}, 'coverage changed')
    print('Detected edits out of 26 per type', dict(counts))
    return counts


def chart(counts):
    """Two groups with the same zero and one unit per edited response."""
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 382" role="img">',
             '<title>Single-event edits detected in a 46-clock simulation</title>',
             '<rect width="920" height="382" rx="15" fill="#101e32"/>',
             '<g font-family="DejaVu Sans, sans-serif" fill="#f4faff">',
             '<text x="34" y="45" font-size="26" font-weight="bold">Can we trust the event log?</text>',
             '<text x="35" y="76" fill="#bfd2e8" font-size="17">ArrayScope   /   46 model clocks   /   26 responses edited one at a time</text>']
    for k, (key, title) in enumerate([('VALID','Response omitted'), ('READY event','READY label reversed')]):
        y = 117+k*114
        lines.append(f'<text x="35" y="{y}" font-size="18" font-weight="bold">{title}</text>')
        for j, (source, label, color) in enumerate([('events','Event stability','#ffc278'),
                                                  ('raw','Raw cross-check','#54e1c4')]):
            n = counts[source+' '+key]
            h = y+16+j*32
            lines += [f'<text x="35" y="{h+16}" font-size="16">{label}</text>',
                      f'<rect x="220" y="{h}" width="546" height="20" fill="#324662"/>',
                      f'<rect x="220" y="{h}" width="{21*n}" height="20" fill="{color}"/>',
                      f'<text x="790" y="{h+16}" font-size="17" fill="{color}">{n} / 26</text>']
    lines += ['<text x="35" y="353" font-size="16" fill="#bfd2e8">Synthetic log edits only. Both scores exclude the full schedule predictor.</text>',
              '</g>', '</svg>']
    return '\n'.join(lines)+'\n'


def study(binary, protected):
    pulse, flex = seed('hold_pulse'), seed('reply_flex_exposed')
    raw, events = clean(binary, pulse)
    counts = corrupt_log(pulse, raw, events)
    saved = {'ingress.csv': raw, 'ingress.events': events}
    twice = replace(pulse, first=6, second=7, mask='1011')
    _, trace = clean(binary, twice)
    window = list(frames(trace))[5:9]
    require([r[0] if r else op for _, op, r in window] == ['hold','reset','reset','drop'],
            'lost adjacent reset coverage')
    tail = replace(BASE, shape=(1,2,1), first=3, second=4, mask='1011', stalls=1)
    _, trace = clean(binary, tail)
    require([(t, r[0]) for t, op, r in frames(trace) if op=='tail' and r] ==
            [(17,'hold-copy'), (18,'discard')], 'lost held tail coverage')
    single = Case(2, 4, '1011', 3, 8, 'pool', 'double', 20, 1, 1)
    _, trace = clean(binary, single)
    require(any(line.startswith('discard ') for line in trace), 'no single copy')
    for c, mode, t, ready, byte in [(pulse,'pulse',42,0,-16),
                                    (flex,'late',42,1,-16), (flex,'reset',19,1,-15)]:
        baseline, _ = clean(binary, c)
        result = capture(protected, c, mode)
        require(result.returncode == 2, 'expected receiver rejection')
        *rows, error = result.stderr.splitlines()
        require(error == f'changed held reply {t} {ready} {byte}', error)
        prefix = result.stdout.splitlines()
        issue = rejected(c, rows, prefix)
        last = decode(rows)[-1]
        good = decode(baseline)[t]
        require(rows[:-1] == baseline[:t+1] and issue['edge'] == t and
                last == good._replace(data=(byte, *good.data[1:])), 'unrelated change')
        print(f'{mode} held from {issue["start"]}, rejected at {t}, '
              f'READY={ready}, d0={good.data[0]} -> {byte}')
        if mode == 'pulse':
            saved.update({'ingress_rejected.csv': rows, 'ingress_rejected.events': prefix})
    files = {name: '\n'.join(lines)+'\n' for name, lines in saved.items()}
    files['ingress.svg'] = chart(counts)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        files = study(WATCH, build(Path(tmp)/'protected', True))
    for name, content in files.items():
        path = HERE/name
        if args.check:
            require(path.read_text() == content, 'stale '+name)
        else:
            path.write_text(content)


if __name__ == '__main__':
    main()
