"""Exact tile scheduling for small ArrayScope problems with optional lookahead.

A state is (remaining tile mask, panel tags from oldest to newest). All output
tiles are independent. At any state these two values determine every possible
next cost and successor. Minimize the transfer clocks, then bytes, of each
possible first tile, after subtracting hidden beats, plus the optimal remaining suffix. Compute and writeback
costs are constant across permutations. Ties use row-major tile IDs to make
the reported path reproducible. The eight-tile ceiling bounds the search.
"""

import argparse
from functools import lru_cache
import json


def plan(m, k, n, *, size=4, cache=2, bandwidth=8, stage=0, stalls=0):
    for name, value, lo, hi in [
        ("stage", stage, 0, 4096), ("stalls", stalls, 0, 1),
        ("M", m, 1, 128), ("K", k, 1, 128), ("N", n, 1, 128),
        ("size", size, 1, 16), ("cache", cache, 2, 128), ("bandwidth", bandwidth, 1, 65536),
    ]:
        if not isinstance(value, int) or not lo <= value <= hi:
            raise ValueError(f"{name} must be an integer in [{lo}, {hi}]")

    rows, cols = range(0, m, size), range(0, n, size)
    if len(rows) * len(cols) > 8:
        raise ValueError("exact planning supports up to 8 output tiles")

    def clocks(count):
        return (count + bandwidth - 1) // bandwidth

    origins = [(i, j) for i in rows for j in cols]
    panels = []
    windows = {}
    compute = store = holds = 0
    for i, j in origins:
        h, w = min(m - i, size), min(n - j, size)
        steps = k + h + w - 2
        pause = stalls * ((steps + 2) // 5)
        windows[(("A", i), ("B", j))] = steps + pause
        compute += steps
        holds += pause
        store += clocks(h * w * 4)
        panels.append(((("A", i), h * k), (("B", j), k * w)))

    def advance(tags, tile):
        (a, a_bytes), (b, b_bytes) = panels[tile]
        # Both operands are pinned before eviction, with B most recent.
        updated = tuple(t for t in tags if t != a and t != b) + (a, b)
        x = 0 if a in tags else a_bytes
        y = 0 if b in tags else b_bytes
        beats = clocks(x) + clocks(y)
        # The newest pair identifies the previous tile, even after cache hits.
        budget = windows.get(tags[-2:], 0)
        hidden = max(cost for cost, volume in [
            (0, 0), (clocks(x), x), (clocks(y), y), (beats, x+y)
        ] if volume <= stage and cost <= budget)
        return updated[-cache:], beats - hidden, x + y, (x > 0) + (y > 0), hidden

    row = tuple(range(len(origins)))
    col = sorted(row, key=lambda t: origins[t][::-1])
    snake = sorted(row, key=lambda t: (t // len(cols), -t if (t // len(cols)) % 2 else t))

    @lru_cache(maxsize=None)
    def best(mask, tags):
        if not mask:
            return 0, 0, ()
        candidates = []
        for t in row:
            bit = 1 << t
            if mask & bit:
                state, latency, amount, _, _ = advance(tags, t)
                delay, traffic, suffix = best(mask ^ bit, state)
                candidates.append((latency + delay, amount + traffic, (t,) + suffix))
        return min(candidates)

    def report(path):
        tags = ()
        load = read_bytes = misses = hidden = 0
        for t in path:
            tags, latency, amount, count, saved = advance(tags, t)
            hidden += saved
            load += latency
            read_bytes += amount
            misses += count
        extra = dict(hidden=hidden, stall=holds) if stage or stalls else {}
        return dict(**extra, cycles=compute + store + load + holds, compute=compute, store=store,
                    load=load, read_bytes=read_bytes, write_bytes=4 * m * n,
                    hits=2 * len(path) - misses, misses=misses,
                    order=[list(origins[t]) for t in path])

    # If every tag fits, each panel is fetched exactly once in any order.
    # Even a compulsory load can move off the critical path with lookahead.
    shortcut = not stage and cache >= len(rows) + len(cols)
    optimum = row if shortcut else best((1 << len(row)) - 1, ())[2]
    states = best.cache_info().currsize
    best.cache_clear()
    return dict(m=m, k=k, n=n, size=size, cache=cache, bandwidth=bandwidth,
                stalls=bool(stalls), stage=stage, states=states, optimal=report(optimum), row=report(row),
                col=report(col), snake=report(snake))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for dim in "mkn":
        parser.add_argument(dim, type=int, metavar=dim.upper())
    parser.add_argument("--size", type=int, default=4)
    parser.add_argument("--cache", type=int, default=2)
    parser.add_argument("--bandwidth", type=int, default=8)
    parser.add_argument("--stage", type=int, default=0)
    parser.add_argument("--stalls", type=int, choices=[0, 1], default=0)
    args = parser.parse_args()
    try:
        result = plan(**vars(args))
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
