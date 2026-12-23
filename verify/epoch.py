"""Exact costs of repeated observations in a stable interval."""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import lru_cache

from .edges import require
from .launch import choices, initial
from .phase_filter import advance


def decision(mask, useful, safe):
    require(mask > 0 and not useful & ~safe, 'inconsistent phase set')
    if not mask & useful:
        return 'B'
    return 'O' if mask & ~safe else 'P'


def closure(classes, useful, safe):
    """Find every reachable intersection, including evidence after a decision.

    The reference keeps observing hypothetical greedy jobs even after it has
    decided. This is stronger than stopping at the first conclusive word.
    """
    seen = {(1 << 27)-1}
    todo = list(seen)
    edges = []
    while todo:
        old = todo.pop()
        state = decision(old, useful, safe)
        for mask in sorted(classes):
            new = old & mask
            if not new:
                continue
            reduced = decision(mask, useful, safe) if state == 'O' else state
            require(reduced == decision(new, useful, safe), 'lost information')
            edges.append((old, mask, new, reduced))
            if new not in seen:
                seen.add(new)
                todo.append(new)
    return sorted(edges)


def correlated(job, rival, length):
    """Count jointly by indistinguishability and gain on the very same word.

    Compare greedy to a losing rival while simultaneously executing a paused
    copy of the true phase. A mismatch permanently removes the rival.
    """
    require(type(length) is int and 0 <= length <= 24, 'bad horizon')
    jobs = (job, rival)
    low = tuple(replace(j, ready='1'+'0'*63) for j in jobs)
    frontier = Counter({(initial(job), initial(rival), initial(job)): 1})
    result = Counter()
    for t in range(7, 64):
        @lru_cache(None)
        def step(index, state, bit, skip=False):
            if isinstance(state, int):
                return None, state
            j = (jobs if bit else low)[index]
            event, nxt = advance(j, t, state)
            if skip:
                nxt = choices(j, t, state)[1]
            return event, t+3 if nxt[0] == j.count and not nxt[1] else nxt

        following = Counter()
        for (a, b, c), count in frontier.items():
            for bit in ((0, 1) if 8 <= t < 8+length else (1,)):
                event, x = step(0, a, bit)
                y = None
                if b is not None:
                    alt, other = step(1, b, bit)
                    if alt == event:
                        y = other
                _, z = step(0, c, bit, t == 7)
                if isinstance(x, int) and isinstance(z, int):
                    require(y is None or x == y, 'different drain times')
                    result[y is not None, x-z] += count << max(0, 7+length-t)
                else:
                    following[x, y, z] += count
        frontier = following
        if not frontier:
            break
    require(not frontier and sum(result.values()) == 1 << length, 'lost words')
    return result


@dataclass(frozen=True)
class Profile:
    mixed: Fraction
    gain: Fraction
    repeated_gain: Fraction
    baseline: Fraction


def costs(profiles, n, budget, repeat=False):
    """Mean clocks saved and mean observations per interval, before fees."""
    require(type(n) is int and type(budget) is int and 0 <= budget < n and profiles,
            'bad observation budget')
    saved = reads = Fraction()
    for p in profiles:
        if repeat:
            # A mixed first word stays mixed forever.
            reads += int(budget > 0) + max(0, budget-1)*p.mixed
            saved += (n-1)*p.repeated_gain if budget else 0
        else:
            # On attempt i, only i-1 consecutive inconclusive words reach us.
            undecided = Fraction(1)
            for i in range(1, budget+1):
                reads += undecided
                saved += undecided*(1-p.mixed)*p.gain*(n-i)
                undecided *= p.mixed
    return saved/len(profiles), reads/len(profiles)


def distribution(joint, n, budget, repeat):
    """Count intervals by net clocks, charging one clock per observation.

    Keys of joint are (still mixed, realizable gain if already decided).
    For a phase that cannot benefit the gain is always zero.
    """
    require(type(n) is int and type(budget) is int and 0 <= budget < n and joint,
            'bad interval')
    size = sum(joint.values())
    result = Counter()
    if not budget:
        return Counter({0: size if repeat else size**n})
    if repeat:
        for (mixed, gain), count in joint.items():
            result[-budget if mixed else (n-1)*gain-1] += count
        return result

    # All non-mixed observations stop the search. A fresh word then
    # contributes an independent gain on each subsequent job.
    marginal = Counter()
    ambiguous = 0
    for (mixed, gain), count in joint.items():
        marginal[gain] += count
        if mixed:
            ambiguous += count
    suffix = Counter({0: 1})
    for attempt in range(n-1, 0, -1):
        longer = Counter()
        for old, ways in suffix.items():
            for gain, weight in marginal.items():
                longer[old+gain] += ways*weight
        suffix = longer
        if attempt <= budget:
            first = ambiguous**(attempt-1)*(size-ambiguous)
            for gain, ways in suffix.items():
                result[gain-attempt] += first*ways
    result[-budget] += ambiguous**budget*size**(n-budget)
    require(sum(result.values()) == size**n, 'lost sequences')
    return +result
