"""Exact extra wire selection for a finite set of paired 8-bit traces."""
from itertools import combinations

WIRES = tuple(f'D{i}' for i in range(8)) + ('index0','index1','last','valid','fire')
ALL = (1 << len(WIRES))-1


def sample(beat):
    if type(beat) is not list or len(beat)!=4 or any(type(x)!=int for x in beat):
        raise ValueError('expected four integer fields')
    index,data,last,fire = beat
    if beat==[-1,0,0,0]:
        return 0
    if not (0<=index<4 and 0<=data<=255 and last in (0,1) and fire in (0,1)):
        raise ValueError('invalid byte beat')
    return data | index<<8 | last<<10 | 1<<11 | fire<<12


def differences(reference, observed):
    """Compare aligned wall clocks. Idle drives zero on every probe."""
    if not reference or len(reference)!=len(observed):
        raise ValueError('expected aligned nonempty captures')
    changed = []
    for t,(a,b) in enumerate(zip(reference,observed,strict=True)):
        diff = sample(a)^sample(b)
        if diff:
            changed.append((t,diff))
    return changed


def minimum(masks):
    """A selected subset must intersect every nonempty difference set."""
    rows = tuple(masks)
    if any(type(v)!=int or not 0<v<=ALL for v in rows):
        raise ValueError('each target needs at least one distinguishing wire')
    required = set(rows)
    for size in range(len(WIRES)+1):
        answers = []
        for group in combinations(range(len(WIRES)),size):
            mask = sum(1<<i for i in group)
            if all(mask & v for v in required):
                answers.append(mask)
        if answers:
            return answers
