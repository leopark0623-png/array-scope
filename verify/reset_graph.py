"""Reachability at soft reset boundaries for the two-tag round-robin port."""
from collections import deque
from functools import lru_cache
from typing import NamedTuple


class Port(NamedTuple):
    reply_first: bool = False
    # In service order. Remaining delay at the next clock, then physical tag.
    pending: tuple = ()


class Pair(NamedTuple):
    phase: int
    eager: Port
    candidate: Port


class Visit(NamedTuple):
    resets: tuple
    spans: tuple
    children: tuple

    @property
    def penalty(self):
        return self.spans[1] - self.spans[0]


def interval(port, phase, delays, mask, timeout, *, through_setup=False):
    """Finish one uninterrupted job, also taking snapshots before clocks 0..4 or through setup.

    At each snapshot substitute X for that clock. Only accepted transfers
    survive and time advances through the reset. Older ties stay first.
    """
    prefer = port.reply_first
    live = list(port.pending)
    cuts = []
    word = release = 0
    held = None
    # At most six transfers, each bounded by one service period plus
    # the maximum delay or feedback timer. Fail loudly on lost progress.
    limit = 6 * (len(mask) + max(*delays, timeout))
    for t in range(limit+1):
        if through_setup or t <= 4:
            cuts.append(Port(prefer, tuple((max(0, due-t-1), tag)
                                           for due, tag in live)))
        if word == 2 and not live:
            if len(cuts) < 5:
                raise ValueError('setup shorter than reset window')
            return t, tuple(cuts)
        if word < 2 and held is None and t >= release:
            used = {tag for _, tag in live}
            held = next((tag for tag in (0,1) if tag not in used), None)
        if mask[(phase+t) % len(mask)] == '0':
            continue
        if live and live[0][0] <= t and (prefer or held is None):
            live.pop(0)
            prefer = False
            release = 0
        elif held is not None:
            live.append((t+delays[word], held))
            live.sort(key=lambda item: item[0])  # stable on equal due dates
            prefer = True
            word += 1
            held = None
            release = t+timeout
    raise ValueError('no progress within service bound')


def explore(delays, mask, timeout, *, ready=None):
    """First X at 1..4. By default use gaps of 1..5.

    With a publication mask, include every X sampled by BOTH controllers,
    including a reset on the first ready V. Larger gaps resolve separately.
    """
    if ready is not None and (not isinstance(ready,str) or len(ready) not in (1,5)
                              or '1' not in ready or set(ready)-set('01')):
        raise ValueError('publication period must divide five and provide service')
    if (len(delays) != 2 or any(type(n) is not int or n not in (1,2,4,8) for n in delays)
            or not isinstance(mask, str) or len(mask) != 5 or set(mask) != set('01')
            or type(timeout) is not int or not 1 <= timeout <= 8):
        raise ValueError('expected calibrated latencies, nonconstant five-bit mask and H=1..8')

    @lru_cache(maxsize=None)
    def run(port, phase, h):
        length, cuts = interval(port, phase, delays, mask, h, through_setup=ready is not None)
        # The scalar tail is I, A, B, T, M, C and one or more V attempts.
        span = length + 7
        if ready is not None:
            while ready[(phase+span-1) % len(ready)] == '0':
                span += 1
            # Reply service finishes setup with no live tag and read priority.
            # No scalar spill or setup arbitration occurs through publication.
            if cuts[-1] != Port():
                raise ValueError('unexpected live port on activation')
            cuts += (Port(),) * (span-len(cuts))
        return span, cuts

    def expansion(state):
        left, a = run(state.eager, state.phase, 1)
        right, b = run(state.candidate, state.phase, timeout)
        children = tuple(Pair((state.phase+i+1) % len(mask), a[i], b[i])
                         for i in range(min(len(a),len(b))))
        return (left, right), children

    _, first = expansion(Pair(0, Port(), Port()))
    paths = {first[t]: (t,) for t in range(1,5)}
    todo = deque(paths)
    graph = {}
    while todo:
        state = todo.popleft()
        path = paths[state]
        spans, children = expansion(state)
        graph[state] = Visit(path, spans, children)
        for gap, child in enumerate(children, 1):
            if child not in paths:
                paths[child] = path + (path[-1]+gap,)
                todo.append(child)
    run.cache_clear()
    return graph
