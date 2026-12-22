"""Count finite READY words while both issue policies see the same environment."""
from dataclasses import dataclass, replace
from functools import lru_cache

from .edges import require
from .launch import choices, initial


@dataclass(frozen=True)
class Bound:
    histogram: dict
    joint: dict
    witnesses: dict
    slowest: tuple
    peak: int


def count_words(length, cap):
    # Split at the first high bit, including the all-low word if permitted.
    ways = [1]
    for n in range(1, length + 1):
        ways.append(int(n <= cap) + sum(ways[max(0, n-1-cap):]))
    return ways[-1]


def search(job, length, cap):
    """A one-clock pause relative to bypass. Both return to greedy issue."""
    require(type(length) is int and type(cap) is int and 0 <= cap <= length <= 24,
            'bad READY horizon or burst cap')
    require(job.begin + length < 64 and job.ready == '1'*64, 'expected a high baseline')
    start = choices(job, job.begin, initial(job))
    require(len(start) == 2, 'first grant unavailable')

    # A completed branch retains its cycle count even if its peer is still live.
    def step(t, state, ready):
        if isinstance(state, int):
            return state
        nxt = choices(ready, t, state)[0]
        return t + 3 if nxt[0] == job.count and not nxt[1] else nxt

    low = replace(job, ready='1' + '0'*63)
    frontier = {(*start, 0): (1, (0, 0))}
    peak = 1
    for t in range(job.begin+1, job.begin+length+1):
        following = {}
        cache = {}

        def advance(s, stall):
            if (s, stall) not in cache:
                cache[s, stall] = step(t, s, low if stall else job)
            return cache[s, stall]

        for (a, b, run), (count, (zeros, word)) in frontier.items():
            for stall in range(1 + int(run < cap)):
                key = advance(a, stall), advance(b, stall), run+1 if stall else 0
                candidate = zeros+stall, 2*word+stall
                old, best = following.get(key, (0, candidate))
                following[key] = old+count, min(best, candidate)
        frontier = following
        peak = max(peak, len(frontier))

    @lru_cache(None)
    def drain(s):
        for t in range(job.begin+length+1, 64):
            if isinstance(s, int):
                return s
            s = step(t, s, job)
        require(isinstance(s, int), 'read spans READY table wrap')
        return s

    hist, joint, witnesses = {}, {}, {}
    maxima = (0, 0)
    for (a, b, _), (count, candidate) in frontier.items():
        x, y = drain(a), drain(b)
        delta = y-x
        joint[x, y] = joint.get((x, y), 0)+count
        maxima = max(maxima[0], x), max(maxima[1], y)
        hist[delta] = hist.get(delta, 0)+count
        witnesses[delta] = min(witnesses.get(delta, candidate), candidate)
    require(sum(hist.values()) == count_words(length, cap), 'lost READY words')
    masks = {d: ''.join('0' if bits & (1 << i) else '1' for i in reversed(range(length)))
             for d, (_, bits) in witnesses.items()}
    return Bound(hist, joint, masks, maxima, peak)


def screen(histograms, known):
    """Use a guaranteed flight prefix available before the first issue."""
    require(type(known) is int and 0 <= known <= 3 and histograms,
            'bad prefix information')
    groups = {}
    for phase, hist in histograms.items():
        require(len(phase) == 3 and hist and all(n > 0 for n in hist.values()),
                'missing phase data')
        groups.setdefault(phase[:known], []).append(phase)
    enabled = []
    for group in groups.values():
        if all(max(histograms[p]) <= 0 for p in group) and any(
                min(histograms[p]) < 0 for p in group):
            enabled.extend(group)
    return sorted(enabled)
