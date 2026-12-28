"""Recover the advance schedule of a calibrated square tile from parity."""
import argparse
import json
from pathlib import Path


def check(n, expected, samples):
    if type(n) is not int or not 1 <= n <= 16:
        raise ValueError('expected a square size from 1 to 16')
    if (not isinstance(expected,str) or len(expected)>256 or set(expected)-set('01')
            or expected.count('1') != 3*n-2):
        raise ValueError('expected a complete binary schedule of at most 256 clocks')
    if (not isinstance(samples,str) or len(samples)!=len(expected)+1
            or set(samples)-set('01') or samples[0]!='0'):
        raise ValueError('expected a zero reset and one bit per clock')
    observed = ''.join('1' if p!=q else '0' for p,q in zip(samples,samples[1:]))
    differences = [i for i,(x,y) in enumerate(zip(expected,observed),1) if x!=y]
    status = ('inconsistent' if observed.count('1') != 3*n-2 else
              'shifted' if differences else 'match')
    return dict(status=status, recovered=observed, clocks=differences,
                first=differences[0] if differences else None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('size', type=int)
    cli.add_argument('schedule')
    cli.add_argument('capture',type=Path)
    args = cli.parse_args()
    try:
        with args.capture.open('rb') as f:
            s = f.read(260).decode('ascii')
        result = check(args.size,args.schedule,s.removesuffix('\n').removesuffix('\r'))
    except (OSError,ValueError) as exc:
        cli.error(str(exc))
    print(json.dumps(result))
    return int(result['status']!='match')


if __name__=='__main__':
    raise SystemExit(main())
