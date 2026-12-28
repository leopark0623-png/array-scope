"""Compare one post-edge mesh bit per clock against the requested schedule."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from . import edges, replay
from .edges import require


def drive(size, source):
    return subprocess.check_output([edges.ROOT/'build/replay',str(size),'--phase'],
                                   input=source.encode('ascii'),timeout=30).decode('ascii')


def compare(case, recording):
    clocks = edges.validate(case)
    bits = recording.removesuffix('\n').removesuffix('\r') if recording.endswith('\n') else recording
    require(len(bits)==clocks and not set(bits)-set('01'), 'expected one binary digit per clock')
    first = None
    changed = 0
    clock = 0
    recovered = []
    for epoch, e in enumerate(case['epochs']):
        require(bits[clock]=='0', f'nonzero reset at clock {clock}')
        observed = []
        for local, control in enumerate(e['enable'],1):
            t = clock+local
            value = str(int(bits[t]!=bits[t-1]))
            observed.append(value)
            if control!=value:
                changed += 1
                if first is None:
                    first = dict(clock=t,epoch=epoch,local=local,requested=int(control),decoded=int(value))
        clock += 1+len(observed)
        recovered.append(''.join(observed))
    return dict(clocks=clocks,first=first,differences=changed,recovered=recovered)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('size',type=int)
    parser.add_argument('pins',type=Path)
    parser.add_argument('--compare',type=Path,help='compare an external bit recording')
    args = parser.parse_args()
    with args.pins.open('rb') as f:
        source = f.read(200000*97+8).decode('ascii')
    case = replay.decode(args.size,source)
    if args.compare:
        with args.compare.open('rb') as f:
            recording = f.read(edges.validate(case)+3).decode('ascii')
    else:
        recording = drive(args.size,source)
    result = compare(case,recording)
    print(json.dumps(result))
    return int(result['first'] is not None)


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        print(exc,file=sys.stderr)
        sys.exit(2)
