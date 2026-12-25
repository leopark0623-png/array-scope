"""Search bounded return service and replay witnesses through both models."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.fetch import case
from examples.reshape import checked_bounds
from verify.recovery_search import Scenario, State, finishes, step
from verify.restart_bound import gap

POLICIES = (0, 2, 3, 4, 5)
PRESETS = (
    Scenario(1, 2, 1, 4, 2),
    Scenario(5, 4, 4, 8, 3),
    Scenario(5, 4, 2, 3, 4),
    Scenario(2, 3, 3, 4, 1),
    Scenario(1, 2, 2, 3, 2),
)


def replay(c, publication, mask):
    """Check the entire tagged prefix, the final fence and the scalar value."""
    c.validate()
    if len(mask) > 32 or gap(mask) > c.gap or len(mask)+6 != publication:
        raise ValueError('invalid service witness')
    args, opts = case(resets=(c.first, c.second), fetch=None, ack=mask)
    opts['tags'] = (2, c.a, c.b)
    if c.feedback:
        opts['feedback'] = c.feedback
    job, recovery = checked_bounds(args, opts)
    events = job['events']
    state = State()
    issues, replies = [], []
    for t, bit in enumerate(mask):
        state, edge = step(c, t, state, int(bit))
        actual = events[t]
        if tuple(actual[:len(edge)]) != edge:
            raise ValueError((c, mask, t, actual, edge))
        if actual[0] == 'G':
            if actual[4]:
                issues.append([t, actual[3], actual[1], actual[2]//8])
            if actual[6]:
                replies.append([t, actual[5]])
    if (state.live or state.sent != 2 or events[len(mask)-1][0] != 'G'
            or ''.join(e[0] for e in events[len(mask):]) != 'IABTMCV'
            or job['commit'] != [2, publication] or job['c'] != [-16256]
            or recovery.observed != publication-c.second):
        raise ValueError((c, mask, publication, job['commit']))
    return [mask, issues, replies]


def analyze(c):
    exact = finishes(c)
    greedy, = finishes(c, greedy=True).items()
    if greedy[0] not in exact:
        raise ValueError('missing feasible completion')
    return exact, greedy


def report(c, deadline=None):
    exact, greedy = analyze(c)
    print('A B X1 X2 G timeout', *c)
    print('possible recovery clocks', *(t-c.second for t in sorted(exact)))
    for name, (t, bits) in [('greedy', greedy), ('worst', (max(exact), exact[max(exact)]))]:
        _, issues, replies = replay(c, t, bits)
        print(name, t-c.second, 'V', t, 'grants', bits, 'issue', [i[0] for i in issues],
              'retire', [r[0] for r in replies])
    bound = greedy[0]-c.second if deadline is None else deadline
    miss = min((t for t in exact if t-c.second > bound), default=None)
    if miss is None:
        print('deadline', bound, 'holds')
    else:
        replay(c, miss, exact[miss])
        print('deadline', bound, 'first miss at V', miss, 'grants', exact[miss])


def sweep():
    baseline = {}
    for h in POLICIES:
        misses = peak = longest = largest = count = 0
        shortest = None
        diff = []
        for a, b, x, dx, g in product(range(1, 6), range(1, 6), range(1, 5),
                                       range(1, 5), range(1, 5)):
            if a == b:
                continue
            c = Scenario(a, b, x, x+dx, g, h)
            exact, greedy = analyze(c)
            last = max(exact)
            replay(c, *greedy)
            replay(c, last, exact[last])
            count += 2
            if last > greedy[0]:
                misses += 1
                first = min(t for t in exact if t > greedy[0])
                if first != last:
                    replay(c, first, exact[first])
                    count += 1
                if shortest is None or first < shortest[0]:
                    shortest = first, tuple(c), exact[first]
            largest = max(largest, last-greedy[0])
            longest = max(longest, len(exact[last]))
            peak = max(peak, last-c.second)
            if not h:
                baseline[c[:5]] = last
            diff.append(last-baseline[c[:5]])
        print('timeout', h, 'cases', len(diff), 'replays', count, 'greedy misses', misses,
              'max error', largest, 'worst recovery', peak, 'max bits', longest,
              'faster/tie/slower', sum(d < 0 for d in diff), diff.count(0),
              sum(d > 0 for d in diff), 'delta', min(diff), max(diff),
              'earliest greedy miss', shortest, flush=True)


def dataset():
    rows = []
    for c in PRESETS:
        policies = {}
        for h in POLICIES:
            q = c._replace(feedback=h)
            exact, greedy = analyze(q)
            policies[h] = [replay(q, *greedy),
                           [replay(q, t, exact[t]) for t in sorted(exact)]]
        rows.append([c[:5], policies])
    return 'const samples = ' + json.dumps(rows, separators=(',', ':')) + ';\n'


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--sweep', action='store_true')
    group.add_argument('--write', action='store_true', help='refresh the offline replay data')
    group.add_argument('--check', action='store_true', help='verify the offline replay data')
    group.add_argument('--case', nargs=6, type=int, metavar=('A','B','X1','X2','G','H'))
    parser.add_argument('--deadline', type=int, help='clocks from X2, defaults to greedy result')
    opt = parser.parse_args()
    if opt.deadline is not None and (opt.deadline < 0 or opt.write or opt.check or opt.sweep):
        parser.error('supply a nonnegative deadline for a single case')
    if opt.sweep:
        sweep()
    elif opt.write or opt.check:
        data = dataset()
        path = ROOT/'examples'/'adversary-data.js'
        if opt.write:
            path.write_text(data, encoding='utf-8')
        elif path.read_text(encoding='utf-8') != data:
            sys.exit('stale replay data')
    else:
        try:
            report(Scenario(*opt.case) if opt.case else PRESETS[0], opt.deadline)
        except ValueError as error:
            parser.error(str(error))
