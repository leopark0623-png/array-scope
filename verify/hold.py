"""Check response stability from one framed, four-lane watch capture."""
import argparse
import json
from pathlib import Path
import sys

HELD = {'hold': 'live', 'old': 'cancelled', 'hold-copy': 'copy'}
READY = {'take': 'live', 'drop': 'cancelled', 'discard': 'copy'}
OTHER = {'balance', 'admit', 'latency', 'issue', 'collect', 'grant', 'select', 'beat', 'wait'}


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def packet(fields):
    need(len(fields) in (5, 7, 9, 11), 'invalid packet length')
    words = tuple(map(int, fields))
    need(all(str(x) == token for x, token in zip(words, fields)), 'noncanonical integer')
    tag, slot, seq = words[:3]
    lanes = words[3::2]
    need(0 <= tag < 4 and 0 <= slot < 2 and 0 <= seq < 8, 'invalid ID')
    need(all(0 <= x < 4 for x in lanes) and tuple(sorted(set(lanes))) == lanes,
         'invalid lane order')
    need(all(-128 <= x <= 127 for x in words[4::2]), 'invalid signed byte')
    return words


def frames(lines):
    """One response or idle per clock. Link work can coexist with reset."""
    t, tail, response, dirty, done = 0, None, None, False, False
    for line in lines:
        words = line.split()
        need(words and not done, 'blank or extra record')
        op, args = words[0], words[1:]
        if op == 'end':
            need(not dirty and t and len(args) >= 2, 'unfinished frame or missing product')
            need(int(args[0]) == (t if tail is None else tail), 'publication clock mismatch')
            list(map(int, args[1:]))
            done = True
        elif op in ('tick', 'tail', 'reset'):
            need(args == [str(t)], f'expected edge {t}')
            need(tail is None or op == 'tail', 'resumed after publication')
            need(op != 'reset' or response is None, 'response during reset')
            if op == 'tail' and tail is None:
                tail = t
            yield t, op, response
            t += 1
            response, dirty = None, False
        else:
            dirty = True
            if op in HELD or op in READY:
                need(response is None, f'multiple replies at edge {t}')
                response = op, packet(args)
            else:
                need(op in OTHER, 'unknown event or unproven capture')
    need(done, 'missing end record')


def audit(lines):
    """Compare all reoffers to the first stalled sample, including the transfer."""
    first = None
    locked = None
    counts = dict(edges=0, stalls=0, transfers=0, checks=0, resets_held=0)
    for t, edge, response in frames(lines):
        counts['edges'] += 1
        if edge == 'reset':
            if locked is not None:
                counts['resets_held'] += 1
                if kind == 'live':
                    kind = 'cancelled'
            continue
        op, actual = response or ('idle', None)
        state = HELD.get(op, READY.get(op))
        if locked is not None:
            counts['checks'] += 1
            reason = None
            if actual is None:
                reason = 'withdrawn'
            elif actual[:3] != locked[:3]:
                reason = 'ID'
            elif actual[3::2] != locked[3::2]:
                reason = 'lanes'
            elif actual != locked:
                reason = 'payload'
            elif state != kind:
                reason = 'classification'
            if reason and first is None:
                first = dict(start=start, edge=t, reason=reason, expected=list(locked),
                             observed=list(actual) if actual else None,
                             expected_kind=kind, observed_kind=state)
        if op in READY:
            counts['transfers'] += 1
            locked = None
        elif op in HELD:
            counts['stalls'] += 1
            if locked is None:
                start, kind, locked = t, state, actual
    if locked is not None and first is None:
        first = dict(start=start, edge=counts['edges'], reason='unresolved at end')
    return dict(**counts, first=first)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    args = parser.parse_args()
    try:
        with args.capture.open(encoding='utf-8') as stream:
            report = audit(stream)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(report['first'] is not None)


if __name__ == '__main__':
    sys.exit(main())
