"""Check the C++ launch gate against sample deadlines on a wall clock."""
import argparse
from collections import deque
from itertools import islice, product
import re
import subprocess

PREFIX = ('', '0', '1', '00', '01', '10', '11')
INITIAL = (0, '')
DEMO = (3, 2, 1, 0, 2)
EXE = 'build/launch-gate'


def masks():
    for mask in range(128):
        tree = {p for i, p in enumerate(PREFIX) if mask & (1 << i)}
        if all(p[:-1] in tree for p in tree):
            yield mask


def configurations():
    for m in masks():
        for d, a, b, mode in product((1, 2, 3), (0, 1), (0, 1), range(3)):
            yield m, d, a, b, mode
        for a, b in ((0, 0), (0, 8), (8, 0), (8, 8)):
            yield m, 0, a, b, 0
            for mode in range(3):
                yield m, 64, a, b, mode


def full_grid(mask=None):
    for m in masks():
        if mask is None or m == mask:
            for d, a, b, mode in product(range(65), range(9), range(9), range(3)):
                if d or not mode:
                    yield m, d, a, b, mode


def reference(config):
    mask, delay, first, second, mode = config
    prefixes = {p for i, p in enumerate(PREFIX) if mask & (1 << i)}
    # Earliest action after 0, 1, 2 or 3 samples. Never wait after a leaf.
    start = int(mode == 2)
    sampled = [start, start + 1, start + 2 + first, start + 3 + first + second]
    due = [start, start + 1 + first, start + 2 + first + second]

    def edge(state, pins):
        age, history = state
        if pins >= 4:
            return 'X', INITIAL
        concurrent = mode == 1 and age == 0
        if mode and age == 0:
            if pins & 2:
                return ('R' if start else 'd'), (1, 'skip')
            if start:
                return 'R', (1, '')
        count = len(history)
        if history == 'skip':
            release = start + 1
        elif history in prefixes:
            if age < due[count]:
                return 'W', (age + 1, history)
            return ('s' if concurrent else 'S'), (age + 1, history + str(pins % 2))
        else:
            release = sampled[count] + delay
        if age >= release:
            return 'L', state
        return ('d' if concurrent else 'D'), (age + 1, history)
    return edge


def parse(line):
    words = line.split()
    if not words or len(words) % 8:
        raise ValueError('missing pin transition')
    edges = []
    for word in words:
        if not re.fullmatch('[XRSsWDdL][0-9]+', word) or int(word[1:]) >= len(words)//8:
            raise ValueError('invalid transition ' + word)
        edges.append((word[0], int(word[1:])))
    return edges


def graphs(configs, exe=EXE):
    requests = [' '.join(map(str, config)) + '\n' for config in configs]
    lines = subprocess.check_output([exe], input=''.join(requests), text=True).splitlines()
    if len(lines) != len(requests):
        raise ValueError('missing or extra graph')
    return map(parse, lines)


class Mismatch(Exception):
    def __init__(self, config, path, expected, actual):
        self.path = path
        args = ' '.join(map(str, config))
        super().__init__(f'expected {expected}, got {actual} at edge {len(path)-1}. '
                         f'Replay with --config {args} --replay {path}')


def check(config, graph):
    edge = reference(config)
    queue = deque([(0, INITIAL, '')])
    seen = {(0, INITIAL)}
    while queue:
        node, state, path = queue.popleft()
        for pins in range(8):
            actual, child = graph[node*8 + pins]
            expected, after = edge(state, pins)
            if actual != expected:
                raise Mismatch(config, path + str(pins), expected, actual)
            pair = (child, after)
            if pair not in seen:
                seen.add(pair)
                queue.append((*pair, path + str(pins)))
    if len({node for node, state in seen})*8 != len(graph):
        raise ValueError('unreachable graph row')
    return len(seen)


def replay(config, graph, path):
    node, state, edge = 0, INITIAL, reference(config)
    for i, digit in enumerate(path):
        pins = int(digit)
        expected, state = edge(state, pins)
        actual, node = graph[node*8 + pins]
        yield i, pins, expected, actual


def missed_restart(graph):
    # Negative control. Keep the stale lookup state even though reset is visible.
    changed = graph.copy()
    for pos in range(0, len(graph), 8):
        if graph[pos][0] == 'W':
            for pins in range(4, 8):
                changed[pos + pins] = ('X', pos//8)
    return changed


def batches(configs, exe):
    source = iter(configs)
    while True:
        batch = list(islice(source, 256))
        if not batch:
            return
        yield from zip(batch, graphs(batch, exe))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', default=EXE)
    parser.add_argument('--config', nargs=5, type=int, metavar=('MASK','DELAY','G1','G2','MODE'))
    parser.add_argument('--replay', help='one octal digit per edge, bits reset/read/response')
    parser.add_argument('--stale', action='store_true', help='inject a lookup reset fault')
    parser.add_argument('--full', action='store_true', help='all valid delays, masks, gaps and modes')
    parser.add_argument('--mask', type=int, choices=list(masks()), help='one mask of the full grid')
    args = parser.parse_args()
    if args.mask is not None and not args.full:
        parser.error('--mask requires --full')
    if args.full and (args.config or args.stale or args.replay is not None):
        parser.error('--full is a sweep only')
    configs = [args.config or DEMO] if args.config or args.replay or args.stale else list(configurations())
    if args.full:
        configs = full_grid(args.mask)
    pairs = total = 0
    for config, graph in batches(configs, args.exe):
        total += 1
        if args.stale:
            graph = missed_restart(graph)
        if args.replay is not None:
            if not re.fullmatch('[0-7]+', args.replay):
                parser.error('expected one or more digits from 0 to 7')
            print('edge  pins  reference  graph')
            mismatch = False
            for i, pins, expected, actual in replay(config, graph, args.replay):
                print(f'{i:4}  {pins:03b}       {expected}         {actual}', '*' if expected != actual else '')
                mismatch |= expected != actual
            return int(mismatch)
        try:
            pairs += check(config, graph)
        except Mismatch as error:
            print(error, '--stale' if args.stale else '')
            return 1
    print(total, 'configurations,', pairs, 'reachable state pairs,',
          pairs*8, 'transitions including', pairs*4, 'resets')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
