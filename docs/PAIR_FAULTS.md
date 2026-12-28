# When two missing additions look like one

[ArrayScope](../README.md) · [Interactive fault lab](../pair-faults.html) · [Two-sum baseline](SUM_MOMENTS.md)

At clock 5, four cells should add 1, 3, 3 and 1. Remove the additions at cells 0 and 2. Then try 1 and 3. Both pairs leave the same three differences (4, 6, 12), even though the output row is different. A useful diagnostic must keep both explanations.

## Reproduce the ambiguity

From the project root, use a C++17 compiler, Python 3 and Node.js.

```sh
make pair-faults-check
build/replay 4 --squared < examples/pair-pins.txt > build/pair-clean.txt
python3 -B -m verify.sum_moments --squared 4 examples/pair-pins.txt build/pair-clean.txt
python3 -B -m verify.sum_moments --squared 4 examples/pair-pins.txt examples/pair-recording.txt
```

The first check exits 0. The last exits 1 by design. The [recording](../examples/pair-recording.txt) disagrees at clocks 5 through 9, starting at advance 4. The hold at clock 6 preserves the error. The first mismatch reports two candidate pairs, with zero-based row, column and dot-product term plus each omitted product. Invalid input exits 2.

Open the fault lab locally or generate a self-contained copy with `python3 -B examples/pair_faults.py --page build/pairs.html` using a new filename. Select **Two possible pairs**, then reverse all four switches. Compare the registers with the unchanged differences. Try **Hidden quartet** to see the detection limit.

## What an extra field buys

The [replay sampler](../src/sum_moments.hpp) reads every post-edge accumulator Sᵢ. Physical index i is row × mesh side + column. The original `--moments` stream and checker still accept two fields. With `--squared`, both producer and checker use three fields per clock.

| Field | Formula | Largest legal positive value at 16 × 16, K = 128 | Signed bits |
|---|---|---:|---:|
| Total | Σ Sᵢ | 536,870,912 | 31 |
| Weighted | Σ i Sᵢ | 68,451,041,280 | 37 |
| Squared index | Σ i² Sᵢ | 11,659,494,031,360 | 45 |

The last field weights the signed accumulator by the square of its position. All inputs equal to −128 give the maximum. The extra 45 bits raise the calculated payload from 68 to 113 bits per clock, excluding pins, events and framing. The model uses 64-bit arithmetic. Files store canonical signed decimal integers separated by single spaces, with LF or CRLF and a final newline. Hardware reduction cost, timing and physical bandwidth remain unmeasured.

## Decode the first divergence

The [Python checker](../verify/sum_moments.py) recomputes dot-product prefixes from [packed stimuli](../examples/pair-pins.txt). It compares every clock but searches for the cause only at the first discrepancy. Reset and hold have no scheduled additions. For each active nonzero product x at i, its contribution is (x, ix, i²x). An omitted zero leaves no arithmetic evidence.

For residual D = expected − recorded, look up D minus each contribution in a table of earlier contributions. Each key identifies at most one cell because the position is the second entry divided by the first. This lists every distinct pair once in expected linear time and space in the active population. The independent oracle enumerates every single and pair and groups them by their readings.

For two nonzero omissions x and y at distinct cells i and j, expanding the moments gives

**D₀D₂ − D₁² = xy(i − j)².**

A single omission always gives zero. A pair always gives a nonzero result, including opposite signs and zero total. Three nonzero errors at distinct cells cannot vanish together. If all three readings vanished, any two would have to imitate the negative of the third, contradicting the same identity. A matching triple can still hide four errors. The checker uses Python integers for the determinant because multiplying two legal field values can exceed signed 64-bit range.

## Controlled experiment

The [injection driver](../tests/pair_faults.cpp) branches from the same clean C++ state before advance 31 of a 16 × 16 tile with depth 31. Each of the 256 cells has an active product. The [generator](../examples/pair_faults.py) sets A to ones and assigns B so the products at that edge follow the chosen pattern. Only the two additions are suppressed in a temporary build. The harness checks every cell sum and count on that edge. Each workload covers all 32,640 unordered pairs. The wide trials stop at the affected edge.

| Products in physical order | Fields | Unique pair | Ambiguous | Single also fits | Peak candidates |
|---|---:|---:|---:|---:|---:|
| All +1 | 2 | 4 | 32,636 | 0 | 128 |
| All +1 | 3 | 32,640 | 0 | 0 | 1 |
| Repeated [1, 3, 3, 1, −2, 2, −1, 4] | 2 | 209 | 32,431 | 597 | 63 |
| Same mixed pattern | 3 | 31,402 | 1,238 | 0 | 2 |

Unique means the injected pair was the only matching set among all singles and pairs. A single fit is a subset of ambiguous trials. The comparison gives both field counts the same search procedure. The two-field CLI retains its original single-fault contract. These synthetic counts describe two particular input patterns and one advance.

## Limits of the diagnosis

The interactive traces use all 16 subsets of four cells for each of five patterns. They run from reset through retirement. The cell displays show actual C++ registers. The alternatives come from the exhaustive oracle.

| Products | Omitted cells | Result |
|---|---|---|
| 1, 2, 1, −1 | 0, 2 | Two sums also fit cell 1. The third excludes it. |
| 1, −2, 1, −1 | 0, 1, 2 | The first two differences vanish. The third is 2. |
| 1, 3, 3, 1 | 0, 2 | Both pairs described above fit all three fields. |
| 1, −3, 3, 1 | 0, 1, 2 | All three readings point to cell 3, which worked. |
| 1, −3, 3, −1 | All four | Every difference vanishes. |

The candidate list assumes a clean pre-edge state, correct operands and one or two nonzero additions omitted on the same advance. Earlier hidden errors, unrelated register corruption and larger fault sets can invalidate this inference. Retain full register traces for confirmation.
