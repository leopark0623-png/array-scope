# From 400 clocks to a single blocked read

[ArrayScope](../README.md) · [Move the wait](../reduction.html) · [Reproducer](../examples/reduce_study.py) · [Reduced input](../examples/reduced.txt)

The output matrix is correct in every replay on this page. One internal register is wrong in just one of the 21 single-wait runs. How can a regression test keep the exact conditions that reveal the error?

## Reproduce it

Extract the project ZIP and run the following from its root with the [standard tools](../README.md#reproduce-the-experiment).

```sh
make
python3 -B examples/reduce_study.py
./build/arrayscope --resume 1 --trace 1 --inspect 1 --size 1 --cache 2 --bandwidth 1 --stage 2 --delays 1 --path 0,2,3,1 < examples/reduced.txt
make check
```

The Python command compiles a temporary C++ variant, runs the reduction and prints the reduced input and comparison data. The direct CLI command runs the clean model. The last command rebuilds and checks the recorded artifacts. Open [reduction.html](../reduction.html) locally and switch between **No waits**, **R3** and **W1**.

This is a deliberately injected, timing-dependent version of the [stale cache byte experiment](CACHE.md). If the first beat of a prefetched A panel is blocked, the temporary build can latch an evicted A byte and select it on a subsequent hit. The production executable has no fault switch. The inputs and delays are synthetic.

| Measurement | Seed | Reduced |
| --- | ---: | ---: |
| M × K × N | 4 × 4 × 4 | 2 × 1 × 2 |
| Products | 64 | 4 |
| Blocked clocks | 264 | 1 |
| Total clocks | 400 | 23 |
| First divergent edge, zero-based | 72 | 13 |
| Expected / observed east register | 9 / −7 | 9 / −7 |
| Final product | Correct | Correct |

The reduction removes 94.25% of the simulated clocks in the failing trace. This describes the size of the test case. It says nothing about accelerator speed or host processing time.

## Why R3 matters

The reduced job multiplies the column (−7, 9) by the row (3, 0). A single processing element computes output IDs 0, 2, 3, 1. R3 denotes the third input read in acceptance order. All clocks below refer to the failing reduced replay.

| Clock | Evidence |
| ---: | --- |
| 2 | The port offers 9 for A[1,0] during the previous tile. Ready is low. |
| 3 | The same byte is accepted during drain. The staging buffer holds it until the next tile starts. |
| 8 | The first use forwards 9 and computes 9 × 3 = 27. |
| 13 | Reusing A[1,0] forwards −7. Both −7 × 0 and 9 × 0 give zero. |

The five input bytes and sixteen output bytes cross a one-byte port. The study moves a single blocked clock to every one of these 21 transfers and also checks a zero-wait control. Only R3 triggers the mutation. W1 and R3 both take 23 clocks. A latency check alone would miss the difference.

## How to trace an operand

The [lineage checker](../verify/lineage.py) takes the inspected stream JSON, original matrix pairs and optional explicit route. It calls the independent [register checker](../verify/residency.py), then reconstructs the expected source of each active operand at the first bad edge. It verifies held read offers, byte offsets, packed panel contents at use, read counts and scripted delays. It tracks resident panels by tag, discards history on reset and associates each byte with the accepting clock and lane. It keeps prefetched bytes separate until the target tile starts.

At cell (r,c), the active reduction index is the last executed step minus r and c. A hold preserves the last executed step. A uses offset rK + q. B uses offset qW + c, where W is the current tile width. An inactive cell has no live operand. A sum-only discrepancy may depend on earlier terms.

The source tells us which value should have arrived. The trace cannot determine the physical origin of a wrong byte from its value alone. In this controlled experiment the temporary source edit identifies the victim. Separate tests check full port timing and output writes. Aborted partial fills are discarded before a new generation begins.

## What the reducer preserves

The [reducer](../verify/shrink.py) takes a Case and a replay function. Each trial removes one input row, one reduction index from both matrices, one output column or some wait clocks. Shape changes filter and renumber the route, then truncate the two ordinal wait lists to the new lengths. A delay may therefore move to a different operand. Every candidate is run again.

The acceptance test preserves the first mismatching fields, expected and observed bad operand bytes, their cache hit and prefetch status, and whether the final matrix agrees with an independent dot product. It permits the cycle and coordinates to move. It tries smaller wait values individually because failure need not be monotone. After the last change it tests all remaining single edits and reruns the final case for stability.

The result is locally minimal under these edits. A different route, joint edits or different operand values may give a smaller case. The reducer targets one uninterrupted job with a 1 × 1 mesh, two cache slots, a two-byte stage, one-byte transfers, at most 16 output tiles and K ≤ 8. Reset and replacement are covered by [lineage tests](../tests/test_lineage.py) separately. RTL timing and physical resource usage remain unmeasured.
