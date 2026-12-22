"""Synthesize a conservative decision from projected, past pin histories."""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations

from .edges import require
from .pause import search

# Each trace consists of three samples per signal, most significant bit first.
CHANNELS = {'T': (0,), 'R': (0, 1), 'V': (2,)}


@lru_cache(None)
def safe(job):
    return max(search(job, 24, 24).histogram) <= 0


def classify(traces, channels):
    """Partition on observed bits. Any unsafe member vetoes its entire class."""
    require(channels in CHANNELS and traces, 'bad observation set')
    samples = [(c, t) for c in CHANNELS[channels] for t in range(3)]
    best = []
    for size in range(len(samples)+1):
        options = []
        for subset in combinations(samples, size):
            groups = defaultdict(list)
            for key, (bits, _) in traces.items():
                obs = tuple(bits[c] >> (2-t) & 1 for c, t in subset)
                groups[obs].append(key)
            enabled = {k for group in groups.values() if all(traces[x][1] for x in group)
                       for k in group}
            options.append((subset, enabled))
        best.append(max(options, key=lambda pair: len(pair[1])))
    return best


def pins(log):
    values = [0, 0, 0]
    require(len(log) >= 4, 'short observation')
    for _, slot, ready, _, _ in log[1:4]:
        valid = int(slot >= 0)
        for i, bit in enumerate((ready & valid, ready, valid)):
            values[i] = 2*values[i] + bit
    return tuple(values)
