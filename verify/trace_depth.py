"""Worst-case whole-record capacity over all periodic placements of ready edges."""
from math import gcd


def capacity(period, grants, spacing, words):
    """Return (slots, witness length in records), or None for unstable load.

    The source starts empty and offers a new record every spacing clocks.
    A final transfer frees the head before an arrival on the same edge.
    """
    if (any(type(x) is not int or x<=0 for x in (period,grants,spacing,words))
            or grants>period):
        raise ValueError('expected positive counts with grants <= period')
    if words*period > grants*spacing:
        return None
    worst = 0
    for n in range(1,grants//gcd(grants,words)+1):
        beats = n*words
        windows = (beats+grants-1)//grants
        latest = beats + windows*(period-grants)
        slots = (latest+spacing-1)//spacing - (n-1)
        if slots>worst:
            worst = slots
            witness = n
    return worst,witness
