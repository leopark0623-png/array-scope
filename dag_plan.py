"""Exact size and latency search for at most three idle READY samples."""
from dataclasses import dataclass, replace
from itertools import product
from functools import lru_cache

from rom_plan import Choice, Profile, Tree, estimate


@dataclass(frozen=True)
class Program:
    nodes: tuple
    bits: str

    @property
    def size(self):
        return len(self.bits)


def compile_dag(tree, share=True):
    """Intern ordered child pairs. Identical edges still perform one read."""
    nodes = []

    def visit(t, depth):
        if t.action in ('R', 'C', '!'):
            return 'RC!'.index(t.action)
        if depth >= 3 or t.action != '?' or len(t.children) != 2:
            raise ValueError('invalid three-sample tree')
        pair = tuple(visit(child, depth+1) for child in t.children)
        if share and pair in nodes:
            return 3 + nodes.index(pair)
        nodes.append(pair)
        return 2 + len(nodes)

    root = visit(tree, 0)
    if not nodes:
        return Program((), format(root, '02b'))
    width = root.bit_length()
    bits = ''.join(format(i, f'0{width}b') for pair in nodes for i in pair)
    return Program(tuple(nodes), bits)


def alignments(profile, phase):
    """Rotate the latency sequence once per launch. None includes every origin."""
    n = len(profile.latency)
    if phase is not None and (type(phase) is not int or not 0 <= phase < n):
        raise ValueError(f'latency phase must be in 0..{n-1} or all')
    shifts = range(n) if phase is None else (phase,)
    return tuple(dict.fromkeys(profile.latency[i:] + profile.latency[:i] for i in shifts))


def candidates(side, k, profile=Profile(), delay=1, *, gaps=(0,), variable=False,
               latency_phase=0):
    """Enumerate before pruning. Local size dominance can vanish after sharing."""
    if not isinstance(profile, Profile):
        raise ValueError('expected a profile')
    if not isinstance(gaps,tuple) or not gaps or any(type(g) is not int or not 0<=g<=8 for g in gaps):
        raise ValueError('expected a nonempty tuple of lookup gaps in 0..8')
    if type(variable) is not bool:
        raise ValueError('variable must be boolean')
    values = sorted(set(gaps))
    schedules = list(product(values,repeat=2)) if variable else [(g,g) for g in values]
    mask = profile.response
    # A single graph must work across all requested gaps. Only READY bits
    # may partition the group. The controller cannot branch on gap identity.
    phases = [(replace(profile, response=mask[i:] + mask[:i]), gap)
              for i in range(len(mask)) for gap in schedules]

    patterns = alignments(profile, latency_phase)

    # Idle READY is independent of packet latency. Every hidden origin
    # reaches the same terminal, so take the maximum at the terminal.
    @lru_cache(maxsize=None)
    def finish(name, p, elapsed):
        return max(estimate(side,k,name,replace(p,latency=pattern),samples=elapsed,
                            decision_delay=delay).cycles for pattern in patterns)

    def solve(group, t):
        if not group:
            yield Choice(0, Tree('!'))
            return
        for action, name in [('R', 'row'), ('C', 'column')]:
            cost = max(finish(name,p,t+sum(gap[:max(t-1,0)])) for p,gap in group)
            yield Choice(cost, Tree(action))
        if t == 3:
            return
        bins = [[], []]
        for p,gap in group:
            clock = 1 + t + sum(gap[:t])
            bins[int(p.response[clock % len(mask)])].append((p,gap))
        for a,b in product(*(solve(g,t+1) for g in bins)):
            tree = Tree('?', a.tree.leaves+b.tree.leaves, (a.tree,b.tree))
            yield Choice(max(a.worst,b.worst), tree)
    yield from solve(phases, 0)


def frontier(choices, share=True):
    best = {}
    for choice in choices:
        program = compile_dag(choice.tree, share)
        size = program.size
        if size not in best or choice.worst < best[size][0].worst:
            best[size] = choice, program
    result = []
    for _, pair in sorted(best.items()):
        if not result or pair[0].worst < result[-1][0].worst:
            result.append(pair)
    return result


def timed_frontier(searches):
    """Merge (decision delay, frontier) pairs, breaking size/cost ties by delay."""
    best = {}
    for delay, plans in searches:
        for choice, image in plans:
            old = best.get(image.size)
            if old is None or (choice.worst, delay) < (old[0].worst, old[2]):
                best[image.size] = choice, image, delay
    result = []
    for _, plan in sorted(best.items()):
        if not result or plan[0].worst < result[-1][0].worst:
            result.append(plan)
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('side', type=int)
    parser.add_argument('k', type=int)
    timing = parser.add_mutually_exclusive_group()
    timing.add_argument('--delay', type=int, default=1)
    timing.add_argument('--pad', type=int, choices=range(1,9),
                        help='search decision delays from one through this limit')
    preset = parser.add_mutually_exclusive_group()
    preset.add_argument('--response', default='10001')
    preset.add_argument('--serial-example', action='store_true', help='serial 0110 example')
    parser.add_argument('--latency-phase', default='0', metavar='N|all',
                        help='fixed zero-based latency rotation or one program for all rotations')
    parser.add_argument('--variable', action='store_true',
                        help='allow each lookup to independently take any listed gap')
    parser.add_argument('--bits', type=int, default=56)
    parser.add_argument('--gaps', default='0', help='comma-separated gaps, e.g. 0,1')
    parser.add_argument('--unshared', action='store_true')
    args = parser.parse_args()
    if args.bits < 2:
        parser.error('need at least two bits')
    try:
        profile = Profile(args.response, (7,1,2,9), 'elastic', True, '10', '001', '01')
        if args.serial_example:
            profile = Profile('0110',(1,8,2,5,3),'serial',False,'110','1001','0001')
        gaps = tuple(map(int,args.gaps.split(',')))
        phase = None if args.latency_phase == "all" else int(args.latency_phase)
        delays = range(1,args.pad+1) if args.pad else (args.delay,)
        plans = timed_frontier(
            (delay, frontier(candidates(args.side, args.k, profile, delay, gaps=gaps,
                                        variable=args.variable,latency_phase=phase), not args.unshared))
            for delay in delays)
    except ValueError as error:
        parser.error(str(error))
    print('bits clocks rules image' + (' delay' if args.pad else ''))
    for choice, program, delay in plans:
        if program.size <= args.bits:
            rules = ','.join(p+a for p,a in choice.tree.terminals())
            print(program.size, choice.worst, rules, program.bits, *([delay] if args.pad else []))
