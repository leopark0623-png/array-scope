"""Compare external request and response grant contracts in ArrayScope."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.fetch import case
from examples.reshape import checked_bounds
from verify.duplex import PORTS, Node, advance, calendar, masks, search
from verify.recovery_search import Scenario
from verify.restart_bound import gap

DEMO = Scenario(1, 1, 2, 3, 2)


def fixture(c, path):
    read, reply = masks(path)
    args, opts = case(resets=(c.first, c.second), fetch=None, ack=reply)
    opts['tags'] = (2, c.a, c.b)
    if c.feedback:
        opts['feedback'] = c.feedback
    return (*args[:4], (read, '1', '1')), opts


def check_edges(c, prefix, events):
    node = Node()
    for t, symbol in enumerate(prefix):
        result = advance(c, t, node, symbol)
        if result is None:
            raise ValueError(f'clock {t} missing grant')
        node, expected = result
        e = events[t]
        got = (e[0], e[4]) if len(expected) == 2 else tuple(e[:len(expected)])
        if expected != got:
            raise ValueError(f'clock {t} expected {expected}, got {got}')
        if node.phase == 'done' and t != len(prefix)-1:
            raise ValueError('trailing grants after load')
    if node.phase != 'done' or [e[0] for e in events[len(prefix):]] != list('TMCV'):
        raise ValueError('incomplete scalar recovery')


def replay(c, mode, v, prefix):
    path = calendar(c, mode, prefix)
    if max(map(gap, masks(path))) > c.gap:
        raise ValueError('gap at calendar boundary')
    job, result = checked_bounds(*fixture(c, path))
    check_edges(c, prefix, job['events'])
    if job['commit'] != [2, v] or job['c'] != [-16256] or result.observed != v-c.second:
        raise ValueError((c, path, job['commit'], v))
    return path, job


def compare(c):
    rows = {mode: search(c, mode) for mode in PORTS}
    if not rows['reserved'].keys() <= rows['shared'].keys() <= rows['separate'].keys():
        raise ValueError('completion sets violate grant inclusion')
    return rows


def sweep():
    for g in (2, 3):
        count = runs = faster = slower = idle = longest = 0
        for a, b, x, dx in product(range(1, 5), range(1, 5), range(1, 4), range(1, 4)):
            c = Scenario(a, b, x, x+dx, g)
            rows = compare(c)
            for mode, timings in rows.items():
                for v, prefix in timings.items():
                    path, _ = replay(c, mode, v, prefix)
                    longest = max(longest, len(path))
                    runs += 1
            count += 1
            faster += max(rows['shared']) < max(rows['separate'])
            slower += min(rows['shared']) > min(rows['separate'])
            idle += rows['shared'].keys() != rows['reserved'].keys()
        print('gap', g, 'cases', count, 'C++ replays', runs, 'longest mask', longest,
              'shared lowers maximum', faster, 'raises minimum', slower,
              'idle changes set', idle, flush=True)


def report(c):
    for mode, timings in compare(c).items():
        print(mode, 'recovery clocks', *(v-c.second for v in sorted(timings)))
        for v in sorted({min(timings), max(timings)}):
            path, _ = replay(c, mode, v, timings[v])
            print(' V', v, 'calendar', path, 'read / reply', *masks(path))


def aggregate():
    # Exactly one opportunity per clock, with a growing gap between replies.
    for period in (2, 3, 4, 8, 16, 32):
        path = 'R'*(period-1)+'P'
        job, result = checked_bounds(*fixture(DEMO, path))
        if job['c'] != [-16256] or job['commit'] != [2, result.observed+3]:
            raise ValueError(path)
        print('one grant per clock, reply every', period, 'recovery', result.observed)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--sweep', action='store_true')
    group.add_argument('--case', type=int, nargs=6, metavar=('A','B','X1','X2','G','H'))
    opt = parser.parse_args()
    try:
        if opt.sweep:
            sweep()
        elif opt.case:
            report(Scenario(*opt.case))
        else:
            report(DEMO)
            aggregate()
    except ValueError as error:
        parser.error(str(error))
