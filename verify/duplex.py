"""Reachable publication times under joint grant constraints."""
from typing import NamedTuple
from verify.recovery_search import State, step

# R = read, P = reply, + = both, . = neither.
PORTS = {'separate': '+RP.', 'shared': 'RP.', 'reserved': 'RP'}


class Node(NamedTuple):
    bank: State = State()
    read_zeros: int = 0
    phase: str = 'G'


def advance(c, t, node, symbol):
    """One external grant pair. Return None for a violated direction bound."""
    read, reply = symbol in 'R+', symbol in 'P+'
    bank, idle, phase = node
    idle = 0 if read else idle+1
    misses = 0 if reply else bank.zeros+1
    if max(idle, misses) >= c.gap:
        return None
    if phase == 'G':
        bank, event = step(c, t, bank, reply, read)
        if t > c.second and bank.sent == 2 and not bank.live:
            phase = 'I'
    else:
        # The same read calendar also controls the two scalar operand loads.
        bank = bank._replace(zeros=misses)
        fire = phase == 'I' or read
        event = (phase, int(fire))
        if fire:
            phase = {'I':'A', 'A':'B', 'B':'done'}[phase]
    return Node(bank, idle, phase), event


def search(c, mode):
    """One grant prefix per possible V, ending on the last operand load."""
    c.validate()
    if mode not in PORTS or (mode != 'separate' and c.gap == 1):
        raise ValueError('infeasible port mode or gap')
    front = {Node(): ''}
    results = {}
    # Serialize all possible remaining work to bound the frontier lifetime.
    limit = c.second + 4*(max(c.a, c.b)+c.gap) + 4*c.gap + c.feedback + 1
    for t in range(limit+1):
        nxt = {}
        for node, prefix in front.items():
            for symbol in PORTS[mode]:
                transition = advance(c, t, node, symbol)
                if transition is None:
                    continue
                after, _ = transition
                if mode != 'separate' and after.read_zeros == after.bank.zeros == c.gap-1:
                    # Both directions would require a grant on the next edge.
                    continue
                if after.phase == 'done':
                    results.setdefault(t+4, prefix+symbol)  # T M C V
                else:
                    nxt.setdefault(after, prefix+symbol)
        if not nxt:
            if not results:
                raise RuntimeError('empty completion set')
            return results
        front = nxt
    raise RuntimeError('incomplete search')


def masks(path):
    return tuple(''.join('1' if s in pair else '0' for s in path) for pair in ('R+', 'P+'))


def calendar(c, mode, prefix):
    """Close the finite witness without changing any observed grants."""
    if not prefix or mode not in PORTS or set(prefix)-set(PORTS[mode]):
        raise ValueError('bad grant prefix')
    # The last load has a read grant. Appending a reply or a reply
    # followed by a read allows either direction to precede clock zero.
    for suffix in (('', '+') if mode == 'separate' else ('', 'P', 'PR')):
        path = prefix+suffix
        if all('0'*c.gap not in mask*2 and '1' in mask for mask in masks(path)):
            if len(path)>32:
                raise ValueError('witness exceeds the replay mask limit')
            return path
    raise ValueError('cannot close grant prefix')
