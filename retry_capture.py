"""Find a minimum uniform-width response sampler for a finite replay catalog."""
from itertools import combinations

COUNT = 15
ALL = (1 << COUNT) - 1


def responses(pair):
    """Both runs start at clock zero. Keep only live acceptance clocks."""
    rows = pair['rows']
    if len(rows) != COUNT:
        raise ValueError('expected fifteen matched grants')
    result = tuple((row[2],row[4]) for row in rows)
    for column in zip(*result):
        if any(type(t) is not int or t < 0 for t in column) or any(
                a >= b for a,b in zip(column,column[1:])):
            raise ValueError('acceptances must increase strictly')
    return result


def target(times):
    return next((i for i,(a,b) in enumerate(times,1) if b < a), 0)


def selection(positions):
    if (not positions or any(type(p) is not int or not 1 <= p <= COUNT for p in positions)
            or list(positions) != sorted(set(positions))):
        raise ValueError('select unique increasing positions from 1 through 15')
    return sum(1 << (p-1) for p in positions)


def capture(times, positions, width):
    selection(positions)
    if type(width) is not int or not 1 <= width <= 10:
        raise ValueError('width must be 1 through 10')
    return ''.join(format(times[p-1][side] % (1 << width), f'0{width}b')
                   for side in (0,1) for p in positions)


def index(catalog, positions, width):
    groups = {}
    for key,times in catalog.items():
        bits = capture(times,positions,width)
        groups.setdefault(bits,{}).setdefault(target(times),[]).append(key)
    return groups


def diagnose(groups, bits):
    if not groups or len(bits) != len(next(iter(groups))) or set(bits)-set('01'):
        raise ValueError('wrong sample length or alphabet')
    group = groups.get(bits,{})
    return dict(state=('unknown' if not group else 'resolved' if len(group)==1 else 'ambiguous'),
                candidates=sorted(group), examples=[group[t][0] for t in sorted(group)])


def constraints(catalog, width):
    # Collapse exact duplicates only after assigning labels from full clocks.
    # If two labels share a full residue vector no selection can separate them.
    modulus = 1 << width
    unique = {}
    for key,times in catalog.items():
        vector = tuple((a % modulus, b % modulus) for a,b in times)
        label = target(times)
        if vector in unique and unique[vector][0] != label:
            return {0:(unique[vector][1],key)}
        unique[vector] = label,key
    conflicts = {}
    for (a,(x,i)),(b,(y,j)) in combinations(unique.items(),2):
        if x != y:
            diff = sum(1 << k for k,(s,t) in enumerate(zip(a,b)) if s != t)
            conflicts.setdefault(diff,(i,j))
    return conflicts


def minimum(catalog, width, contiguous=False):
    """Shortest selection, breaking ties by the earliest ordinal tuple."""
    if not catalog or type(width) is not int or not 1 <= width <= 10:
        raise ValueError('invalid search')
    conflicts = constraints(catalog,width)
    if 0 in conflicts:
        return None
    if not conflicts:
        return ()
    # Hitting a subset also hits any superset.
    required = []
    for mask in sorted(conflicts):
        if not any(m & mask == m for m in required):
            required.append(mask)
    for size in range(1,COUNT+1):
        choices = (combinations(range(1,COUNT+1),size) if not contiguous else
                   (tuple(range(i,i+size)) for i in range(1,COUNT+2-size)))
        for positions in choices:
            chosen = selection(positions)
            if all(m & chosen for m in required):
                return positions
    raise AssertionError('all positions should separate')
