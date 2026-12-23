"""Audit the C++ response port before interpreting any receiver events."""
import argparse
from itertools import zip_longest
import json
from pathlib import Path
from typing import NamedTuple

from verify.hold import READY, frames
from verify.watch import check, predict
from verify.witness import parse

HEADER = 'edge,reset,valid,ready,tag,slot,seq,mask,d0,d1,d2,d3'


class Sample(NamedTuple):
    edge: int
    reset: int
    valid: int
    ready: int
    tag: int
    slot: int
    seq: int
    mask: int
    data: tuple

    def packet(self):
        if not self.valid:
            return None
        lanes = tuple(x for i, v in enumerate(self.data) if self.mask >> i & 1
                      for x in (i, v))
        return (self.tag, self.slot, self.seq, *lanes)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def decode(lines):
    """Strict two-state format. Do not coerce unknown signals into zeroes."""
    rows = iter(lines)
    need(next(rows, None) == HEADER, 'expected ingress header')
    result = []
    for t, row in enumerate(rows):
        fields = row.split(',')
        need(len(fields) == 12, f'column count at edge {t}')
        values = tuple(map(int, fields))
        need(all(str(v) == s for v, s in zip(values, fields)), f'integer at edge {t}')
        p = Sample(*values[:8], values[8:])
        need(p.edge == t, f'expected raw edge {t}')
        need(all(x in (0, 1) for x in p[1:4]), f'control bit at edge {t}')
        need(not (p.reset and p.valid), f'VALID during reset at edge {t}')
        need(0 <= p.tag < 4 and 0 <= p.slot < 2 and 0 <= p.seq < 8, f'ID at edge {t}')
        need(0 <= p.mask < 16 and bool(p.mask) == p.valid, f'mask at edge {t}')
        need(p.valid or not any(p[4:7]), f'idle ID at edge {t}')
        for i, v in enumerate(p.data):
            need(-128 <= v <= 127 and (p.mask >> i & 1 or v == 0), f'd{i} at edge {t}')
        result.append(p)
    need(result, 'empty capture')
    return result


def stability(samples):
    """A reset suppresses transfer but does not release the memory-side offer."""
    held = None
    for p in samples:
        if p.reset:
            continue
        if held and (not p.valid or held[4:] != p[4:]):
            return dict(start=held.edge, edge=p.edge, expected=held.packet(), observed=p.packet())
        if p.ready:
            held = None
        elif p.valid and held is None:
            held = p
    need(held is None, 'incomplete stalled response')
    return None


def controls(c, samples):
    for p in samples:
        t = p.edge
        need(p.reset == (t in (c.first, c.second)), f'reset at edge {t}')
        need(p.ready == int(c.mask[t % len(c.mask)]), f'READY stimulus at edge {t}')


def match(p, frame):
    t, op, event = frame
    need(t == p.edge and (op == 'reset') == p.reset, f'framing at edge {t}')
    need(p.valid == bool(event), f'VALID at edge {t}')
    if event:
        name, words = event
        need(p.ready == (name in READY), f'READY event at edge {t}')
        need(p.packet() == words, f'packet at edge {t}')


def crosscheck(c, raw, events):
    """Compare the two streams without consulting the full schedule predictor."""
    samples = decode(raw)
    controls(c, samples)
    issue = stability(samples)
    need(issue is None, f'unstable response {issue}')
    for p, frame in zip_longest(samples, frames(events)):
        need(p and frame, 'raw and decoded edge counts differ')
        match(p, frame)
    return len(samples)


def compare(c, raw, events):
    events = list(events)
    crosscheck(c, raw, events)
    # Check class, publication, arithmetic and the rest of the event stream too.
    return check(c, events)


def rejected(c, raw, events):
    """Verify a held-byte rejection with no success marker on the final edge."""
    samples = decode(raw)
    controls(c, samples)
    issue = stability(samples)
    last = samples[-1]
    need(issue and issue['edge'] == last.edge, 'expected first violation on final edge')
    reference = list(predict(c))
    baseline = list(frames(reference))
    need(last.edge < len(baseline), 'rejection beyond reference')
    for p in samples[:-1]:
        match(p, baseline[p.edge])
    event = baseline[last.edge][2]
    need(event and last.valid and last.packet()[:3] == event[1][:3] and
         last.packet()[3::2] == event[1][3::2], 'expected byte-only failure')
    # Grant/select/beat can precede the failed offer. No decoded reply or tick
    # can follow it. Compare exactly up to that offer, even for repeated IDs.
    t = 0
    for i, line in enumerate(reference):
        op = line.split()[0]
        if t == last.edge and op == event[0]:
            need(list(events) == reference[:i], 'wrong rejection prefix')
            return issue
        t += op in ('tick', 'reset', 'tail')
    raise ValueError('missing reference offer')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('witness', type=Path, help='JSON containing the stimulus')
    parser.add_argument('raw', type=Path)
    parser.add_argument('events', type=Path)
    args = parser.parse_args()
    try:
        c = parse(json.loads(args.witness.read_text())['stimulus'])
        n = compare(c, args.raw.read_text().splitlines(), args.events.read_text().splitlines())
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(f'{n} response edges agree')


if __name__ == '__main__':
    main()
