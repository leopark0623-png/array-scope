"""Decode the fixed five-bit local write self-test for a 4x4 mesh."""
import argparse
from functools import reduce
from itertools import combinations
import json
from operator import xor
from pathlib import Path


def active(step):
    return [z for z in range(16) if 0 <= step-z//4-z%4 < 4]


def wiring():
    # Intervals open in diagonal order and remain open for four advances.
    # Reuse a label only after its previous owner finishes.
    order = sorted(range(16),key=lambda z:z//4+z%4)
    peak = max(len(active(s)) for s in range(10))
    codes = sorted(range(1,16),key=lambda x:(x.bit_count(),x))
    return tuple(16 | codes[order.index(i)%peak] for i in range(16))


LABEL = wiring()


def fold(cells):
    return reduce(xor,(LABEL[i] for i in cells),0)


def validate(control):
    if (type(control) is not str or len(control)>256 or set(control)-set('01')
            or control.count('1')!=10 or not control.endswith('0')):
        raise ValueError('expected ten advances and a trailing hold within 256 clocks')


def expected(control):
    validate(control)
    # All products are odd. Each active accumulator changes parity once.
    steps = iter(range(10))
    values = [0]
    for go in control:
        values.append(values[-1] ^ (fold(active(next(steps))) if go=='1' else 0))
    return values


def diagnose(control, samples):
    truth = expected(control)
    if len(samples)!=len(truth) or any(type(x) is not int or not 0<=x<32 for x in samples):
        raise ValueError('expected a five-bit sample on reset and every clock')
    errors = [i for i,(a,b) in enumerate(zip(samples,truth)) if a!=b]
    if not errors:
        return dict(status='match',clocks=[])
    result = dict(status='unexplained',clocks=errors)
    t = errors[0]
    if len(errors)!=1 or t==0 or control[t-1]!='1':
        return result
    step = control[:t].count('1')-1
    delta = samples[t]^truth[t]
    candidates = []
    for width in (1,2):
        for cells in combinations(active(step),width):
            if fold(cells)==delta:
                candidates.append([list(divmod(z,4)) for z in cells])
    if candidates:
        result.update(status='single' if len(candidates[0])==1 else 'pair',
                      step=step,delta=delta,candidates=candidates)
    return result


def read(text):
    rows = text.replace('\r\n','\n').removesuffix('\n').split('\n')
    if any(len(row)!=5 or set(row)-set('01') for row in rows):
        raise ValueError('expected one five-bit binary word per row')
    return [int(row,2) for row in rows]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('control')
    cli.add_argument('capture', type=Path)
    args = cli.parse_args()
    try:
        with args.capture.open('rb') as source:
            samples = read(source.read(1800).decode('ascii'))
        report = diagnose(args.control,samples)
    except (ValueError,OSError) as exc:
        cli.error(str(exc))
    print(json.dumps(report))
    return int(report['status']!='match')


if __name__=='__main__':
    raise SystemExit(main())
