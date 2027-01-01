# A deadline for each launch phase

The [fair shared bus](FAIR_BUS.md) lets either channel lose at most one opportunity. On a bursty bus, losing one opportunity can still mean dozens of clocks. Can we move the write slots to reduce that delay without adding bandwidth?

Open the [offline explorer](../wait-bounds.html) after extracting the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). Choose **Aligned slots**, then compare **+2** and **+3**. Try **Frequent reads** to see why a write can have a tighter bound than twice its largest slot gap.

## Same number of slots, different finish

A synthetic 2 × 2 by 2 × 7 product runs on the 2 × 2 C++ array with four tiles, two bytes per transfer, fair arbitration and no packing port limit. Each mask repeats from clock zero. Each direction gets one raw opportunity per eight clocks, with at most one transfer across the bus per clock. Only the write mask changes. Coincident raw opportunities can waste capacity.

| Write mask | Left shift | Worst read / write bound | Observed peak read / write | Clocks through commit |
|---|---:|---:|---:|---:|
| 10000000 | 0 | 16 / 16 | 16 / 16 | 290 |
| 00000001 | 1 | 8 / 8 | 8 / 8 | 249 |
| 00000010 | 2 | 8 / 8 | 8 / 8 | 248 |
| 00000100 | 3 | 8 / 8 | 8 / 8 | 255 |

The read mask stays at `10000000`. Every nonzero shift removes all collisions. Shift 2 saves 42 clocks, or 14.5% of the original job. Shift 3 has the same latency guarantee but takes seven clocks longer than shift 2. The next useful slot depends on when the producer finishes its work. The explorer minimizes the larger channel bound and breaks ties by smallest shift. That selects shift 1 here. To minimize job clocks for this workload, compare the matrix runs.

## How to calculate the deadline

Let a new request assert valid at clock t and keep the same payload until acceptance. Count both the launch and grant clocks, so immediate service takes one clock. Consider arbitrary legal traffic on the other channel and a continuously shared bus. Each direction can hold one offer. Assume the [one-bit arbiter](../src/stream_pins.hpp) starts clear and there is no reset during the wait.

1. For a read, find the first read slot at or after t. If a write slot coincides, a write can arrive there and win. The read then owns the second read slot. Otherwise it must win the first.
2. For a write, find the first write slot s at or after t. A read can take s only if s is also a read slot and a reservation reaches it. Look back to the **immediately preceding read slot** p. It must be a write slot before t, within the active epoch. An intervening read slot would have consumed the reservation.
3. If those conditions hold, present both offers at p with a clear arbiter. The earlier write wins. Hold the denied read and launch the new write at t. The read takes s and the new write wins the second write slot. Otherwise the new write wins at s.

These constructions attain the bounds separately. A simultaneous pair of worst cases need not exist. With read `11` and write `1000`, every write opportunity follows a read-only clock. A reservation cannot survive to a write slot, so four clocks suffice for writes even though twice the largest gap is eight.

For steady traffic, enumerate one least common multiple of the mask lengths and allow history in earlier periods. For the first period after a clear, discard witnesses before the first active clock. With both masks `1`, a fresh write at clock zero wins immediately. A later write may take two clocks. A reset cancels held offers and clears the reservation while the mask clocks keep advancing.

## Reproduce and challenge the result

Run from the project directory with Make, C++17, Python 3.9+ and Node.js 18+.

```sh
make wait-check
python3 -B examples/wait_bounds.py 11001 00000110101
python3 -B examples/wait_bounds.py 10000000 10000000 --matrix
```

- The [Python analyzer](../examples/wait_bounds.py) ranks all cyclic left shifts. Its trace monitor starts a deadline on first valid, checks every held clock and records reset cancellations separately. Use the [pin reference](../tests/pin_reference.py) alongside it to check the actual grant policy and arithmetic. Meeting a deadline alone cannot establish protocol correctness.
- The [C++ explorer](../tests/wait_states.cpp) drives the production arbiter with every legal valid choice. It propagates the reservation and both ages one clock at a time, merging identical states. A whole idle period can precede any execution, so the reachable sets at period boundaries grow until equal. It also follows the first period's launches through their grants. No phase formula selects its winners.
- [Regression tests](../tests/test_wait_bounds.py) compare cold and steady bounds for both directions on all 3,249 ordered mask pairs of lengths 1–5 with at least one set bit per mask, plus three longer cases. The 40,608 phases produce 162,432 comparisons. The [Node test](../tests/wait_bounds.cjs) repeats these against the offline calculator, checks 6,498 shift choices and replays all eight matrix presets with a simulated DOM.
- With both masks set only at phase zero of 64, the C++ trace reaches 128 clocks for a read at 1473–1600 and a write at 1537–1664. Reset at 1664 cancels the write. Reset at 1665 leaves it accepted. Suppressing the grant at 1664 must raise a deadline error immediately, even if reset or end of trace follows.

The 64-bit maximum applies to each mask. The bound excludes time before valid, arbitrary nonperiodic stalls and retry completion. The matrix pipeline restricts which histories occur, so a particular job may wait less. These are software protocol checks and synthetic clock counts. RTL equivalence, browser rendering, area and physical timing remain unverified.

[Back to ArrayScope](../README.md)
