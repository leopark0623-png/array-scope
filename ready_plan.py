"""Choose when to stop sampling a periodic READY signal and launch a corner test."""
import argparse
from dataclasses import dataclass, replace
from typing import NamedTuple

from corner_plan import Profile, estimate


@dataclass(frozen=True)
class Decision:
    worst: int
    action: str
    children: tuple = ()

    def program(self):
        """Serialize reachable leaves for the flight build."""
        def leaves(node, prefix):
            if not node.children:
                yield prefix + ('R' if node.action == 'row' else 'C')
            for bit, child in node.children:
                yield from leaves(child, prefix + bit)
        return ','.join(leaves(self, ''))

    def select(self, observations):
        """Read one bit at a time. Stop without looking past a leaf."""
        bits = iter(observations)
        node, prefix = self, ''
        while node.children:
            bit = next(bits, None)
            if bit not in ('0', '1', 'x'):
                raise ValueError('expected another READY bit')
            node = dict(node.children).get(bit)
            if node is None:
                raise ValueError('observations contradict the configured mask')
            prefix += bit
        return prefix, node.action


class Comparison(NamedTuple):
    immediate: Decision
    blind: tuple  # worst time, fixed delay, action
    fixed: tuple  # worst time, fixed delay, then choose using the observed bits
    adaptive: Decision
    forced: int  # worst time when every run must sample the entire budget


def plan(d, k, p=Profile(), budget=3, *, decision_delay=0, valid_only=False):
    """Minimize worst elapsed clocks across all cyclic shifts of p.response."""
    if type(budget) is not int or not 0 <= budget <= 64 or not isinstance(p, Profile):
        raise ValueError('expected a profile and a sample budget in 0..64')
    if type(valid_only) is not bool:
        raise ValueError('valid_only must be boolean')
    mask = p.response
    phases = sorted({mask[i:] + mask[:i] for i in range(len(mask))})
    costs = {}
    for bits in phases:
        q = replace(p, response=bits)
        costs[bits] = [tuple(estimate(d, k, action, q, samples=t, decision_delay=decision_delay).cycles
                             for action in ('row', 'column')) for t in range(budget + 1)]

    def launch(group, t):
        row, col = (max(values) for values in zip(*(costs[b][t] for b in group)))
        return Decision(row, 'row') if row <= col else Decision(col, 'column')

    fixed = [0] * (budget + 1)

    def solve(group, t):
        stop = launch(group, t)
        fixed[t] = max(fixed[t], stop.worst)
        if t == budget:
            return stop
        # Reset occupies clock zero. Every sample advances all port phases,
        # even after the rotation has already become known.
        split = {}
        for bits in group:
            bit = 'x' if valid_only else bits[(t + 1) % len(bits)]
            split.setdefault(bit, []).append(bits)
        children = tuple((bit, solve(subset, t + 1)) for bit, subset in sorted(split.items()))
        wait = max(child.worst for _, child in children)
        return Decision(wait, 'sample', children) if wait < stop.worst else stop

    adaptive = solve(phases, 0)
    launches = [launch(phases, t) for t in range(budget + 1)]
    blind = min((leaf.worst, t, leaf.action) for t, leaf in enumerate(launches))
    return Comparison(launches[0], blind, min((v, t) for t, v in enumerate(fixed)),
                      adaptive, fixed[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('side', type=int)
    parser.add_argument('k', type=int)
    parser.add_argument('--budget', type=int, default=3)
    parser.add_argument('--decision-delay', type=int, default=0)
    parser.add_argument('--valid-only', action='store_true')
    parser.add_argument('--mode', choices=['serial', 'elastic'], default='elastic')
    parser.add_argument('--latency', default='1,1,5')
    parser.add_argument('--stalls', action='store_true')
    for port in ('response', 'read', 'write', 'commit'):
        parser.add_argument('--' + port, default=getattr(Profile, port))
    args = parser.parse_args()
    try:
        p = Profile(args.response, tuple(map(int, args.latency.split(','))), args.mode,
                    args.stalls, args.read, args.write, args.commit)
        result = plan(args.side, args.k, p, args.budget, decision_delay=args.decision_delay,
                      valid_only=args.valid_only)
    except ValueError as error:
        parser.error(str(error))
    print('Flight --launch-tree', result.adaptive.program())
    print('Worst elapsed clocks including reset, observation and selection')
    print('Launch now:', result.immediate.worst, result.immediate.action)
    print('Blind wait (clocks, delay, test):', *result.blind)
    print('Fixed sample count (clocks, delay):', *result.fixed)
    print('Full budget:', result.forced)
    print('Adaptive:', result.adaptive.worst)

    def show(node, prefix):
        print(prefix or '-', node.action, node.worst)
        for bit, child in node.children:
            show(child, prefix + bit)
    print('observed_bits action worst_clocks')
    show(result.adaptive, '')


if __name__ == '__main__':
    main()
