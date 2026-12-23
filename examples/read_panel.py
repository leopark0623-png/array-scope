"""Compare identical logical read schedules with and without receiver stalls."""
from collections import Counter
from dataclasses import replace
from itertools import islice
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.parity_panel import batch_run, cases, inspect
from verify.edges import require


def panel(binary, mask, slow_read=1):
    counts = Counter()
    best = None
    # Both resets occur before the first read. A pair must therefore
    # traverse the same complete tile route even if its clocks differ.
    it = (replace(c, first=0, second=1, mask=mask) for c in cases())
    while batch := list(islice(it, 24)):
        times = []
        for packed in (False, True):
            result = batch_run(binary, batch, '--packed' if packed else '--sideband',
                               '--slow-read', str(slow_read))
            times.append(inspect(batch, result, packed, counts, slow_read=slow_read))
        for c, a, b in zip(batch, *times, strict=True):
            if a is None or b is None:
                counts['neither' if a==b else 'packed_only' if a is None else 'side_only'] += 1
                continue
            counts['both'] += 1
            counts['slower' if b>a else 'equal' if b==a else 'faster'] += 1
            if b<a:
                counts['oldest_wins' if c.oldest else 'fifo_wins'] += 1
                if best is None or a-b>best['gain']:
                    best = dict(stimulus=c.line().strip(), sideband=a, packed=b, gain=a-b)
    require(sum(counts[k] for k in ('both','neither','side_only','packed_only'))==5580,
            'incomplete panel')
    return dict(counts=dict(counts), largest_gain=best)


if __name__=='__main__':
    for ordinal in (0, 1):
        for mask in ('1', '1011'):
            print(ordinal, mask, panel(ROOT/'build/watch', mask, ordinal), flush=True)
