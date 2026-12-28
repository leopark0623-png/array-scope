# Can two late writes look like one?

[ArrayScope](../README.md) · [Offline experiment](../local-write.html) · [C++ driver](../tests/local_write.cpp) · [Decoder](../verify/local_write.py)

All 16 final sums are right in every run. The failure lasts for just one clock. This self-test asks how much to record to locate a single delayed accumulator write without mistaking two delays for one.

![Pairs that mimic one delay among 258 simultaneous pairs, using three fixed XOR monitors](../examples/local_write.svg)

## Replay the collision

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `local-write.html` locally. Switch between **One late cell** and **Two that look like one**. The clock, stimulus and expected sample stay fixed. Coordinates start at zero.

| Clock 3, step 2 | Sample | XOR with expected | Low four bits of difference |
| --- | --- | --- | --- |
| Clean | 01111 | 00000 | 0000 |
| Cell (1,1) late | 11100 | 10011 | 0011 |
| Cells (0,0) and (0,1) late | 01100 | 00011 | 0011 |

The two cells have labels 10001 and 10010. XOR cancels their leading ones. A single missing product always changes the leading bit. With only the four low bits, even the entire trace cannot disambiguate these two cases because the next clock repairs both.

Select **Four possible pairs** for a different failure. At clock 6, the difference 01010 fits four pairs, including (0,1) with (0,2) and (0,3) with (3,0). The simulator highlights the actual injection. The decoder returns all four possibilities.

## Controlled experiment

A [test-only transformation](../examples/inject_write.py) makes a copy of the C++ mesh under `build`. On one enabled edge it defers one or two active products. The next physical edge commits them before any new work, even during a hold. Link data, tags and the advance count keep their normal timing. This models a transient write delay with catch-up. It assumes the missing product survives and that retirement waits through the drain hold.

The two signed 4 × 4 inputs alternate 127 and −3 for A, and −1 and 5 for B, starting with the first value on even diagonals. Every product is odd. Each update flips exactly one accumulator's low bit. A fixed XOR network combines the labels of all cells whose sum is odd. The decoder predicts the clean signature using just the known schedule and the active cells. XOR with the sample isolates the missing labels.

Cell (r,c) contributes on advances s = r + c + q for q from 0 through 3. Holds do not increment s. The ten active counts are 1, 3, 6, 10, 12, 12, 10, 6, 3, 1. Summing the counts gives 64 single injections. Choosing two distinct active cells at each step gives 258 unordered pairs. These counts describe an exhaustive fault set under this model. They carry no probability weights.

The [previous three-corner monitor](ADVANCE.md) observes the whole mesh moving together. With its original calibration byte A[0,3] = −128 it detects only 10 of these 64 local delays. The five-bit reduction detects 60 on that same stimulus. Four even products leave parity unchanged. Restoring −3 gives 12 of 64 and 64 of 64 respectively. Keep the two calibrations separate.

## Why four bits fall short

Compare memoryless fixed XORs of accumulator low bits sampled every clock. Every active cell needs a distinct nonzero label to tell any single delay apart from clean and all other singles. At the peak, 12 active cells and clean require at least four bits.

For a set S of active labels, a pair x,y looks like a single exactly when x XOR y belongs to S. The [budget search](../examples/write_budget.py) enumerates every subset of the 15 nonzero four-bit words for each active count. Even allowing a different assignment every step, the minimum collision counts in order are 0, 0, 0, 24, 48, 48, 24, 0, 0, 0. Their sum, 144, is a lower bound on any fixed wiring. One fixed assignment attains all ten minima. Its row-major labels in decimal are `4 5 7 12 / 6 8 13 10 / 9 14 11 5 / 15 4 6 7`. The search checks that assignment on the full C++ low-bit recordings.

For five bits, order the cells by increasing r+c, then by row. Cycle through 1, 2, 4, 8, 3, 5, 6, 9, 10, 12, 7, 11 and set bit 4 in every label. The active cells form a contiguous window of at most 12 in this order, so repeated labels never overlap. The high bit separates single from double, and distinct active labels prevent a double from looking clean. Five bits are therefore necessary and sufficient for this specific classification task.

| Fixed assignment | Input terms across XORs | Singles uniquely located when tested alone | Pairs that also fit a single |
| --- | ---: | ---: | ---: |
| Low four bits of the five-bit design | 26 | 64/64 | 165/258 |
| Four bits optimized for pair collisions | 36 | 64/64 | 144/258 |
| Five bits | 42 | 64/64 | 0/258 |

Terms count the set bits across all 16 labels before any logic sharing. These are wiring estimates. The experiment supplies no synthesized area, timing, power or hardware measurements.

## Reproduce and check

Use a C++17 compiler, Make, Python 3.10+ and Node.js 18+ from the project root. Pick a fresh destination for the sample files.

```sh
make local-write-check advance-check
python3 -B examples/local_write.py --example build/late-writes
python3 -B -m verify.local_write 11110111111000 build/late-writes/clean.bits
python3 -B -m verify.local_write 11110111111000 build/late-writes/pair.bits
```

The last command intentionally exits 1 and reports the clock-3 pair. Also try `single.bits` and `ambiguous.bits`. A capture contains one five-bit binary word per line, most significant bit first, beginning with reset at clock 0. Record after every subsequent edge, including holds. The control string contains exactly ten advances (1), ends with a hold (0) and spans at most 256 clocks after reset. Exit 0 means a match, 1 means a discrepancy including an unexplained one, and 2 indicates invalid input.

The [replay](../examples/local_write.py) checks the unmodified probe against an [independent prefix reference](../verify/edges.py), checks every injected sum and link on every clock, recomputes the monitor and checks final dot products. The [tests](../tests/test_local_write.py) group complete traces by equality on four schedules and compare every candidate set with the decoder. The five-bit pair counts by number of possible locations are 15 with one, 24 with two, 75 with three, 84 with four and 60 with five. The Node test exercises all 322 injections with a simulated DOM.

## Limits

Assume one affected step, at most two late writes, trusted control and reliable capture. At step 4, delaying (0,1), (0,2) and (0,3) yields the same signature as delaying (3,0) alone. A damaged sample can also imitate a pair. A matching trace cannot exclude even products, arbitrary arithmetic faults or other failure modes outside the model. No external HDL simulation is included here.
