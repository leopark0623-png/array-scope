"""Drive a mesh capture, compare ordered CSV and localize the first bad edge."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ['e_valid', 'east', 's_valid', 'south', 'sum']
HEADER = ','.join(['clock', 'row', 'col', *FIELDS])
LIMITS = [(0, 1), (-128, 127), (0, 1), (-128, 127), (-2**31, 2**31-1)]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate(case):
    require(type(case) is dict and set(case) == {'size', 'epochs'}, 'expected size and epochs')
    d = case['size']
    require(type(d) is int and 1 <= d <= 16, 'invalid mesh size')
    epochs = case['epochs']
    require(type(epochs) is list and 1 <= len(epochs) <= 256, 'invalid epoch count')
    clocks = 0
    for e in epochs:
        require(type(e) is dict and set(e) == {'a', 'b', 'enable'}, 'invalid epoch')
        a, b, mask = e['a'], e['b'], e['enable']
        require(type(a) is list and 1 <= len(a) <= d and type(b) is list
                and 1 <= len(b) <= 128 and type(b[0]) is list and 1 <= len(b[0]) <= d,
                'invalid dimensions')
        for matrix, width in ((a, len(b)), (b, len(b[0]))):
            for row in matrix:
                require(type(row) is list and len(row) == width and
                        all(type(v) is int and -128 <= v <= 127 for v in row), 'invalid matrix')
        require(type(mask) is str and not set(mask)-set('01') and
                mask.count('1') <= len(a)+len(b)+len(b[0])-2, 'invalid enable')
        clocks += len(mask)+1
        require(clocks*d*d <= 200000, 'too many PE samples')
    return clocks


def drive(case, exe=ROOT/'build'/'probe'):
    validate(case)
    tokens = [case['size'], len(case['epochs'])]
    for e in case['epochs']:
        a, b, mask = e['a'], e['b'], e['enable']
        tokens.extend([len(a), len(b), len(b[0])])
        for row in a+b:
            tokens.extend(row)
        tokens.append(len(mask))
        tokens.extend(mask)
    return subprocess.run([exe], input=' '.join(map(str, tokens)), text=True, check=True,
                          stdout=subprocess.PIPE, timeout=30).stdout


def expected(case):
    """Index dot-product prefix tables by geometric wavefront, without link state."""
    d = case['size']
    for epoch, e in enumerate(case['epochs']):
        a, b = e['a'], e['b']
        cols = list(zip(*b))
        prefixes = {}
        for i, row in enumerate(a):
            for j, col in enumerate(cols):
                sums = [0]
                for x, y in zip(row, col):
                    sums.append(sums[-1] + x*y)
                prefixes[i, j] = sums
        count = 0
        for control in 'R'+e['enable']:
            count += int(control == '1')
            frame = []
            for pos in range(d*d):
                r, c = divmod(pos, d)
                q = count-1-r-c
                if (r, c) not in prefixes or q < 0:
                    sample = [0]*5
                elif q >= len(b):
                    sample = [0, 0, 0, 0, prefixes[r, c][-1]]
                else:
                    sample = [1, a[r][q], 1, b[q][c], prefixes[r, c][q+1]]
                frame.append(sample)
            yield (epoch, control, count, frame)


def compare(case, csv):
    """Reject malformed and reordered samples even after a real mismatch."""
    clocks = validate(case)
    d = case['size']
    rows = iter(csv.splitlines())
    require(next(rows, None) == HEADER, 'wrong CSV header')
    first = None
    incorrect = 0
    frames = []
    for t, (epoch, control, count, truth) in enumerate(expected(case)):
        changes = {}
        for pos, wanted in enumerate(truth):
            i, j = divmod(pos, d)
            line = next(rows, '')
            require(re.fullmatch(r'-?[0-9]{1,11}(,-?[0-9]{1,11}){7}', line),
                    f'missing or malformed sample at {t},{i},{j}')
            tick, r, c, *got = map(int, line.split(','))
            require((tick,r,c) == (t,i,j), f'out of order at {t},{i},{j}')
            require(all(lo <= x <= hi for x, (lo,hi) in zip(got,LIMITS)), 'out of range')
            if wanted != got:
                changes[str(pos)] = got
                incorrect += 1
                if first is None:
                    first = dict(clock=t, row=i, col=j, epoch=epoch, control=control,
                                 fields=[k for k,x,y in zip(FIELDS,wanted,got) if x != y],
                                 expected=wanted, observed=got)
        frames.append([epoch, control, count, truth, changes])
    require(next(rows, None) is None, 'extra CSV row')
    return dict(case=case, first=first, mismatches=incorrect, samples=clocks*d*d, frames=frames)


def witness(result):
    """Keep the input prefix and only the bad samples at its final edge."""
    first = result['first']
    require(first is not None, 'no mismatch')
    case = result['case']
    epochs = case['epochs'][:first['epoch']+1]
    offset = sum(1+len(e['enable']) for e in epochs[:-1])
    epochs[-1] = dict(epochs[-1], enable=epochs[-1]['enable'][:first['clock']-offset])
    return dict(case=dict(size=case['size'], epochs=epochs), first=first,
                changes=result['frames'][first['clock']][4])


def render(reports):
    template = (ROOT/'divergence.html').read_text(encoding='utf8')
    template = template.replace('<script src="examples/retry-pins.js"></script>', '')
    data = json.dumps(reports, separators=(',', ':'))
    page = template.replace('<script src="examples/faults.js"></script>',
                            '<script>window.captures='+data+'</script>')
    return page


def write_html(result, path):
    page = render([result])
    with path.open('x', encoding='utf8') as f:
        f.write(page)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('case', type=Path)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--capture', type=Path, help='write C++ CSV to a new path')
    group.add_argument('--compare', type=Path, help='check an existing CSV instead of running C++')
    p.add_argument('--witness', type=Path, help='write a new first-failure JSON on mismatch')
    p.add_argument('--html', type=Path, help='write a new standalone inspection page')
    args = p.parse_args()
    case = json.loads(args.case.read_text(encoding='utf8'))
    data = args.compare.read_text(encoding='ascii') if args.compare else drive(case)
    result = compare(case, data)
    if args.capture:
        with args.capture.open('x', encoding='ascii') as f:
            f.write(data)
    if result['first'] and args.witness:
        with args.witness.open('x', encoding='utf8') as f:
            json.dump(witness(result), f, indent=2)
            f.write("\n")
    if args.html:
        write_html(result, args.html)
    print(json.dumps({k: result[k] for k in ('samples','mismatches','first')}))
    return int(result['first'] is not None)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as err:
        print(err, file=sys.stderr)
        sys.exit(2)
