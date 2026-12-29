"""Exact size and latency search for at most three idle READY samples."""
from dataclasses import dataclass, replace
from itertools import product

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


def candidates(side, k, profile=Profile(), delay=1, *, gaps=(0,)):
    """Enumerate before pruning. Local size dominance can vanish after sharing."""
    if not isinstance(profile, Profile):
        raise ValueError('expected a profile')
    if not isinstance(gaps,tuple) or not gaps or any(type(g) is not int or not 0<=g<=8 for g in gaps):
        raise ValueError('expected a nonempty tuple of lookup gaps in 0..8')
    mask = profile.response
    # A single graph must work across all requested gaps. Only READY bits
    # may partition the group. The controller cannot branch on gap identity.
    phases = [(replace(profile, response=mask[i:] + mask[:i]), gap)
              for i in range(len(mask)) for gap in sorted(set(gaps))]

    def solve(group, t):
        if not group:
            yield Choice(0, Tree('!'))
            return
        for action, name in [('R', 'row'), ('C', 'column')]:
            cost = max(estimate(side,k,name,p,samples=t+max(t-1,0)*gap,
                                decision_delay=delay).cycles for p,gap in group)
            yield Choice(cost, Tree(action))
        if t == 3:
            return
        bins = [[], []]
        for p,gap in group:
            clock = 1 + t*(1+gap)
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


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('side', type=int)
    parser.add_argument('k', type=int)
    parser.add_argument('--delay', type=int, default=1)
    parser.add_argument('--response', default='10001')
    parser.add_argument('--bits', type=int, default=56)
    parser.add_argument('--gaps', default='0', help='comma-separated fixed gaps, e.g. 0,1')
    parser.add_argument('--unshared', action='store_true')
    args = parser.parse_args()
    if args.bits < 2:
        parser.error('need at least two bits')
    try:
        profile = Profile(args.response, (7,1,2,9), 'elastic', True, '10', '001', '01')
        gaps = tuple(map(int,args.gaps.split(',')))
        plans = frontier(candidates(args.side, args.k, profile, args.delay, gaps=gaps),
                         not args.unshared)
    except ValueError as error:
        parser.error(str(error))
    print('bits clocks rules image')
    for choice, program in plans:
        if program.size <= args.bits:
            rules = ','.join(p+a for p,a in choice.tree.terminals())
            print(program.size, choice.worst, rules, program.bits)
