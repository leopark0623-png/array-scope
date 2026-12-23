"""Enumerate observable return strings with exact dormant READY weights."""
from collections import Counter
from dataclasses import replace
from functools import lru_cache

from .edges import require
from .launch import initial
from .phase_filter import advance


def traces(job, width):
    """Yield (issue string, raw returns, witness prefix, word count)."""
    require(type(width) is int and 0 <= width <= 24 and job.begin == 7 and
            job.count == 4 and job.ready == '1'*64, 'bad monitor fixture')
    low = replace(job, ready='1'+'0'*63)

    @lru_cache(None)
    def step(t, state, bit):
        return advance(job if bit else low, t, state)

    def walk(t, state, issues, returns, word, weight):
        require(t < 64, 'missing completion')
        variable = 8 <= t < 8+width
        offer = step(t, state, True)[0][1]
        # READY cannot affect either queue or observation on an idle edge.
        split = variable and offer >= 0
        for bit in ((True, False) if split else (True,)):
            (issue, slot), nxt = step(t, state, bit)
            a = issues + str(issue+1)
            b = returns + str(0 if slot < 0 else (3 if bit else 1)+slot)
            prefix = word + str(int(bit)) if variable else word
            n = weight*2 if variable and not split else weight
            if nxt[0] == 4 and not nxt[1]:
                yield a, b, prefix.ljust(width, '1'), n << (width-len(prefix))
            else:
                yield from walk(t+1, nxt, a, b, prefix, n)

    yield from walk(7, initial(job), '', '', '', 1)


def enumerate_bus(jobs, width):
    masks, samples = {}, {}
    counts = Counter()
    for i, job in enumerate(jobs):
        for issue, raw, word, weight in traces(job, width):
            key = issue, raw
            old = masks.get(key, 0)
            require(not old & (1 << i), 'duplicate history within phase')
            masks[key] = old | (1 << i)
            samples.setdefault(key, (i, word))
            counts[i] += weight
        require(counts[i] == 1 << width, 'missing receiver words')
    return masks, samples


def compact(raw):
    return raw.translate(str.maketrans('01234', '03312'))


def one_bit(code, raw):
    # Symbol order is idle, hold0, hold1, take0, take1.
    return raw.translate({48+i: 48+((code >> i) & 1) for i in range(5)})


def collisions(masks, samples, pause):
    """Equal-length signals that force different decisions, modulo complement."""
    for code in range(0, 32, 2):
        seen = {}
        for key, mask in masks.items():
            bits = one_bit(code, key[1])
            decision = pause(mask)
            if bits in seen and seen[bits][0] != decision:
                old = seen[bits][1]
                yield code, bits, samples[old], samples[key]
                break
            seen[bits] = decision, key
        else:
            raise ValueError(f'no witness for encoder {code}')
