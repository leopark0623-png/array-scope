"""Minimize worst completion time under a binary selector ROM limit."""
import argparse
from dataclasses import dataclass, replace

from corner_plan import Profile, estimate


@dataclass(frozen=True)
class Tree:
    action: str
    leaves: int = 1
    children: tuple = ()

    def image(self, dense=False):
        """Preorder, with a uniform width determined by the entire tree."""
        payload = (self.leaves - 1).bit_length()

        def encode(node):
            opcode = {'?': '00', 'R': '01', 'C': '10', '!': '11'}[node.action]
            count = node.children[0].leaves if node.children else 0
            if dense:
                code = count + 2 if count else int(opcode, 2) - 1
                yield format(code, f'0{(self.leaves+1).bit_length()}b')
            else:
                yield opcode + (format(count, f'0{payload}b') if payload else '')
            for child in node.children:
                yield from encode(child)
        return ''.join(encode(self))

    def terminals(self, prefix=''):
        if not self.children:
            yield prefix, self.action
        for bit, child in enumerate(self.children):
            yield from child.terminals(prefix + str(bit))

    def select(self, observations):
        node, prefix = self, ''
        stream = iter(observations)
        while node.children:
            bit = next(stream, None)
            if bit not in ('0', '1'):
                raise ValueError('missing binary observation')
            node = node.children[int(bit)]
            prefix += bit
        if node.action == '!':
            raise ValueError('unreachable observation')
        return prefix, 'row' if node.action == 'R' else 'column'


@dataclass(frozen=True)
class Choice:
    worst: int
    tree: Tree


def frontier(d, k, profile=Profile(), *, samples=3, delay=1, limit=8):
    """Keep only strict improvements as the terminal budget increases."""
    if not isinstance(profile, Profile):
        raise ValueError('expected a timing profile')
    if type(samples) is not int or not 0 <= samples <= 64:
        raise ValueError('expected 0..64 samples')
    if type(limit) is not int or not 1 <= limit <= 64:
        raise ValueError('expected 1..64 terminals')
    mask = profile.response
    phases = [replace(profile, response=m)
              for m in sorted({mask[i:] + mask[:i] for i in range(len(mask))})]

    def solve(group, t):
        if not group:
            # A missing child still occupies a terminal. It cannot launch.
            return [Choice(0, Tree('!'))]
        row, col = (max(estimate(d, k, a, q, samples=t, decision_delay=delay).cycles
                        for q in group) for a in ('row', 'column'))
        stop = Choice(row, Tree('R')) if row <= col else Choice(col, Tree('C'))
        if t == samples or t + 1 == limit:
            return [stop]
        bins = [[], []]
        for q in group:
            bins[int(q.response[(t + 1) % len(mask)])].append(q)
        left, right = (solve(bucket, t+1) for bucket in bins)
        options = {1: stop}
        for a in left:
            for b in right:
                size = a.tree.leaves + b.tree.leaves
                if size > limit:
                    break
                worst = max(a.worst, b.worst)
                if size not in options or worst < options[size].worst:
                    options[size] = Choice(worst, Tree('?', size, (a.tree, b.tree)))
        # Both parent operations (sum of space, max of time) are monotone.
        result = []
        for size, option in sorted(options.items()):
            if not result or option.worst < result[-1].worst:
                result.append(option)
        return result

    return solve(phases, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('side', type=int)
    parser.add_argument('k', type=int)
    parser.add_argument('--samples', type=int, default=3)
    parser.add_argument('--delay', type=int, default=1)
    parser.add_argument('--limit', type=int, default=8)
    parser.add_argument('--dense', action='store_true')
    parser.add_argument('--bits', type=int, help='maximum ROM payload bits')
    parser.add_argument('--mode', choices=['serial', 'elastic'], default='elastic')
    parser.add_argument('--latency', default='1,1,5')
    parser.add_argument('--stalls', action='store_true')
    for port in ('response', 'read', 'write', 'commit'):
        parser.add_argument('--' + port, default=getattr(Profile, port))
    args = parser.parse_args()
    try:
        p = Profile(args.response, tuple(map(int, args.latency.split(','))), args.mode,
                    args.stalls, args.read, args.write, args.commit)
        choices = frontier(args.side, args.k, p, samples=args.samples,
                           delay=args.delay, limit=args.limit)
        if args.bits is not None:
            choices = [c for c in choices if len(c.tree.image(args.dense)) <= args.bits]
            if not choices:
                parser.error('the smallest ROM needs two bits')
        direct = frontier(args.side, args.k, p, samples=0, delay=0)[0]
    except ValueError as error:
        parser.error(str(error))
    print('terminals rows bits worst rules image')
    for x in choices:
        t = x.tree
        rules = ','.join(bits + code for bits, code in t.terminals())
        image = t.image(args.dense)
        print(t.leaves, 2*t.leaves-1, len(image), x.worst, rules, image)
    print('Preselected:', direct.tree.action, direct.worst)
    print('If bypass is free:', 'use selector' if choices[-1].worst < direct.worst else 'preselect')


if __name__ == '__main__':
    main()
