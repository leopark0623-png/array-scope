"""Import a packed synchronous mesh VCD and compare settled register values."""
import argparse
from itertools import groupby
import json
from pathlib import Path
import re
import subprocess
import sys

from . import edges, pins
from .edges import require

INPUT = ('reset', 'advance', 'height', 'width', 'wv', 'nv', 'west', 'north')
OUTPUT = ('ev', 'east', 'sv', 'south', 'acc')


def widths(p):
    n = p*p
    return dict(clk=1, reset=1, advance=1, height=5, width=5, wv=p, nv=p,
                west=8*p, north=8*p, ev=n, east=8*n, sv=n, south=8*n, acc=32*n)


def take(tokens):
    word = next(tokens, None)
    require(word is not None, 'truncated VCD')
    return word


def header(tokens, scope, sizes):
    """Bind exact module paths. A reversed bus would reverse the lane contract."""
    stack, signals, codes = [], {}, {}
    unit = None
    while True:
        op = take(tokens)
        words = []
        while (word := take(tokens)) != '$end':
            words.append(word)
        if op in ('$comment', '$date', '$version'):
            continue
        if op == '$timescale':
            unit_text = ''.join(words)
            require(unit is None and re.fullmatch(r'(1|10|100)([munpf]?s)', unit_text),
                    'invalid timescale')
            unit = unit_text
        elif op == '$scope':
            require(len(words) == 2 and '.' not in words[1], 'invalid scope')
            stack.append(words[1])
        elif op == '$upscope':
            require(stack and not words, 'bad upscope')
            stack.pop()
        elif op == '$var':
            require(len(words) in (4, 5) and re.fullmatch('[1-9][0-9]{0,5}', words[1]),
                    'invalid variable')
            kind, width, code, name = words[:4]
            width = int(width)
            require(codes.setdefault(code, width) == width, 'alias width conflict')
            if '.'.join(stack) == scope and name in sizes:
                require(name not in signals and kind in ('reg', 'wire', 'logic')
                        and width == sizes[name] and code not in signals.values(),
                        'ambiguous or incorrect declaration for '+name)
                require(words[4:] == [f'[{width-1}:0]'] or (width == 1 and len(words) == 4),
                        'expected descending range for '+name)
                signals[name] = code
        elif op == '$enddefinitions':
            require(not words and not stack and unit, 'incomplete header')
            require(signals.keys() == sizes.keys(), 'missing signals in '+scope)
            return {code: name for name, code in signals.items()}, codes, unit
        else:
            raise ValueError('unsupported header item '+op)


def changes(tokens, names, codes):
    time = None
    dumping = False
    seen_dump = False
    for item in tokens:
        if item.startswith('#'):
            require(not dumping and re.fullmatch(r'#[0-9]{1,20}', item), 'bad timestamp')
            t = int(item[1:])
            require(t == 0 if time is None else t >= time, 'unordered time or missing #0')
            time = t
            yield time, None, None
        elif item == '$dumpvars':
            require(time == 0 and not seen_dump, 'unexpected dumpvars')
            dumping = seen_dump = True
        elif item == '$end' and dumping:
            dumping = False
        else:
            require(time is not None, 'missing timestamp')
            if item[0] in 'bB':
                bits, code = item[1:].lower(), take(tokens)
            else:
                bits, code = item[0].lower(), item[1:]
                require(codes.get(code) == 1, 'invalid scalar or unsupported command')
            require(code in codes and 0 < len(bits) <= codes[code]
                    and not set(bits)-set('01xz'), 'invalid vector or identifier')
            if code in names:
                yield time, names[code], bits
    require(not dumping, 'unfinished dumpvars')


def number(bits, name, time):
    require(bits and not set(bits)-set('01'), f'unknown {name} at tick {time}')
    return int(bits, 2)


def unpack(data, pos, width):
    value = (data >> (pos*width)) & ((1 << width)-1)
    return value - (1 << width) if width > 1 and value >> (width-1) else value


def decode(case, stream, half, scope='tb'):
    """Require a complete low-high-low cycle per row of the packed stimulus."""
    clocks = edges.validate(case)
    require(type(half) is int and half > 0, 'positive half period required')
    require(re.fullmatch(r'[A-Za-z_][A-Za-z_0-9$]*(?:[.][A-Za-z_][A-Za-z_0-9$]*)*', scope), 'invalid scope')
    require(2*clocks*half < 2**53, 'timestamp outside exact viewer range')
    p = case['size']
    tokens = (token for line in stream for token in line.split())
    names, codes, unit = header(tokens, scope, widths(p))
    vectors = pins.vectors(case)
    expected = iter(vectors.splitlines()[1:])
    state = {}
    rows = [edges.HEADER]
    ticks = []
    phase = 0
    for time, group in groupby(changes(tokens, names, codes), lambda x:x[0]):
        require(time <= phase*half and time <= 2*clocks*half,
                f'missing transition or extra time at tick {time}')
        changed = set()
        for _, name, bits in group:
            if name is None:
                continue
            require(name not in changed, f'multiple changes to {name} at tick {time}')
            changed.add(name)
            state[name] = bits
        transition = time == phase*half
        require(('clk' in changed) == transition, f'wrong clock timing at tick {time}')
        rising = transition and phase % 2 == 1
        if not rising and ticks:
            require(not changed.intersection(OUTPUT), f'output changed off edge at tick {time}')
        if not transition:
            continue
        require(number(state['clk'], 'clk', time) == phase % 2, f'clock polarity at tick {time}')
        phase += 1
        if not rising:
            continue
        # Order within a VCD timestamp cannot resolve an input race.
        require(not changed.intersection(INPUT), f'input on rising edge at tick {time}')
        words = next(expected).split()
        for j, name in enumerate(INPUT):
            value = number(state.get(name), name, time)
            wanted = int(words[j], 10 if j < 4 else 16)
            require(value == wanted, f'clock {len(ticks)} {name} expected {wanted}, saw {value}')
        buses = [number(state.get(name), name, time) for name in OUTPUT]
        for pos in range(p*p):
            sample = [unpack(bus, pos, width) for bus, width in zip(buses,(1,8,1,8,32))]
            rows.append(','.join(map(str, [len(ticks), *divmod(pos,p), *sample])))
        ticks.append(time)
    require(phase == 2*clocks+1, 'incomplete clock train')
    return '\n'.join(rows)+'\n', ticks, unit, vectors


def check(case, stream, half, scope='tb'):
    csv, ticks, unit, stimulus = decode(case, stream, half, scope)
    cpp = pins.verify_boundary(case, stimulus)
    report = edges.compare(case, csv)
    require((report['first'] is None) == (cpp == csv), 'reference disagreement')
    first = report['first']
    report['wave'] = dict(scope=scope, unit=unit, half=half, edges=len(ticks),
                          first_tick=None if first is None else ticks[first['clock']])
    return report, csv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', type=Path)
    parser.add_argument('vcd', type=Path)
    parser.add_argument('--half', type=int, required=True, help='half period in VCD ticks')
    parser.add_argument('--scope', default='tb')
    parser.add_argument('--csv', type=Path)
    parser.add_argument('--witness', type=Path)
    parser.add_argument('--html', type=Path)
    args = parser.parse_args()
    case = json.loads(args.case.read_text(encoding='utf8'))
    with args.vcd.open(encoding='ascii') as stream:
        report, csv = check(case, stream, args.half, args.scope)
    if args.csv:
        with args.csv.open('x', encoding='ascii') as f:
            f.write(csv)
    if args.witness and report['first']:
        with args.witness.open('x', encoding='utf8') as f:
            json.dump(dict(edges.witness(report), wave=report['wave']), f, indent=2)
            f.write('\n')
    if args.html:
        edges.write_html(report, args.html)
    print(json.dumps({k:report[k] for k in ('wave','samples','mismatches','first')}))
    return int(report['first'] is not None)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as err:
        print(err, file=sys.stderr)
        sys.exit(2)
