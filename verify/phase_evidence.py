"""Distinguish an adjacent timing exchange from a damaged phase sample."""
import argparse
import json
from pathlib import Path
import sys

from . import edges, replay
from .edges import require


def predict(case, mode):
    """Return post-edge phase, activity and reset positions in replay order."""
    edges.validate(case)
    require(mode in ('ingress', 'corner', 'either', 'covered'), 'unknown activity mode')
    phase, activity, controls = [], [], []
    for epoch in case['epochs']:
        h, k, w = len(epoch['a']), len(epoch['b']), len(epoch['b'][0])
        count = 0
        for action in 'R' + epoch['enable']:
            count += action == '1'
            incoming = count < k + max(h, w)
            corner = count >= h + w - 1
            hit = (incoming and mode != 'corner') or (corner and mode != 'ingress')
            # A complete tap layout promises exactly one pulse per advance.
            # Use the contract here, independent of the C++ placement.
            if mode == 'covered':
                hit = True
            phase.append(str(count % 2))
            activity.append('1' if action == '1' and hit else '0')
            controls.append(action)
    return ''.join(phase), ''.join(activity), ''.join(controls)


def diagnose(case, phase, activity, mode='either'):
    """Only the phase channel may have a flipped bit. '?' preserves a missing activity slot."""
    reference, expected, control = predict(case, mode)
    for data, alphabet in ((phase, '01'), (activity, '01?')):
        require(type(data) is str and len(data) == len(control) and not set(data)-set(alphabet),
                'expected one symbol per replay clock')
        require(all(data[i] == '0' for i, x in enumerate(control) if x == 'R'),
                'expected zero on local clear')

    def consistent(candidate):
        return all(x in ('?', y) for x, y in zip(activity, candidate))

    changes = [i for i, x in enumerate(phase) if x != reference[i]]
    clock = changes[0] if len(changes) == 1 else None
    matches = []
    if not changes and consistent(expected):
        matches.append('clean')
    if clock is not None:
        if consistent(expected):
            matches.append('bit')
        i = clock
        if control[i:i+2] in ('01', '10'):
            # The same advance, with the same operands, moves to the adjacent slot.
            shifted = expected[:i] + expected[i:i+2][::-1] + expected[i+2:]
            if consistent(shifted):
                matches.append('shift')
    return dict(clock=clock, matches=matches, verdict='inconsistent' if not matches else
                matches[0] if len(matches) == 1 else 'ambiguous')


def recording(path):
    with path.open('rb') as stream:
        text = stream.read(200003).decode('ascii')
    return text.removesuffix('\r\n') if text.endswith('\r\n') else text.removesuffix('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('size', type=int)
    parser.add_argument('pins', type=Path)
    parser.add_argument('phase', type=Path)
    parser.add_argument('activity', type=Path)
    parser.add_argument('--mode', choices=('ingress', 'corner', 'either', 'covered'), default='either')
    args = parser.parse_args()
    with args.pins.open('rb') as stream:
        case = replay.decode(args.size, stream.read(200000*97+8).decode('ascii'))
    result = diagnose(case, recording(args.phase), recording(args.activity), args.mode)
    print(json.dumps(result))
    return int(result['verdict'] != 'clean')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
