# When the counters agree and the answer is wrong

[ArrayScope](../README.md) · [Interactive cancellation experiment](../mac-loss.html#moments) · [Event recording](MAC_LOSS.md)

A processing element (PE) can forward both operands and increment its counter while skipping the addition. How much state would we have to record to find that error? The experiment uses the C++ mesh, synthetic signed inputs and an independent Python reference.

## Reproduce a cancellation

Run from the project root with a C++17 compiler, Python 3 and Node.js.

```sh
make mac-loss-check
build/replay 4 --moments < examples/moment-pins.txt > build/moments.txt
python3 -B -m verify.sum_moments 4 examples/moment-pins.txt build/moments.txt
python3 -B -m verify.sum_moments 4 examples/moment-pins.txt examples/moment-pair.txt
```

The clean command exits 0. The last command deliberately exits 1. At clock 5, advance 4, the expected pair is `-1 -3` and the [recording](../examples/moment-pair.txt) reads `-1 0`. The difference persists for five samples including the hold at clock 6. This is one injection. Exit 2 reports invalid input. To build a single offline page, run `python3 -B examples/mac_loss.py --page build/lab.html` with an unused output filename.

## Two measurements of the same state

The [sampler](../src/sum_moments.hpp) reads every accumulator after each clock. For physical side P, use index i = row × P + column even on a clipped tile. Let Sᵢ be the signed accumulator. Record T = Σ Sᵢ and M = Σ i Sᵢ. Reset gives two zeros. Holds repeat both values. Completed cells retain their sums until reset.

The [checker](../verify/sum_moments.py) reconstructs dot-product prefixes from the [packed inputs](../examples/moment-pins.txt). It compares the reference to every sample, then diagnoses only the first discrepancy. Subtract recorded values from expected values. If one addition of value x was omitted at position i, the residual is (x, i × x). For nonzero x, division gives the physical index. Accept a candidate only on an advance with an exact integer quotient, an active cell and an expected product equal to x. The zero-based term at that cell is advance − row − column − 1. A matching prefix of aggregate samples alone cannot rule out earlier hidden errors.

Each line contains two canonical signed decimal integers separated by one space, with LF or CRLF including the last line. The fields must fit 31 and 37 signed bits respectively. The checker rejects leading zeros, negative zero, plus signs and missing or extra clocks. The file uses text for inspection.

## Results from the C++ injections

The [harness](../tests/mac_loss.cpp) branches from a clean mesh just before each faulty advance. The [study](../examples/mac_loss.py) compiles the injection into a temporary copy and checks each pair of readings against the skipped product and its position. The original count and retirement checks stay enabled. The seven jobs and the event-only baseline are in the [missing MAC study](MAC_LOSS.md).

| One addition omitted | Trials | Counter mismatches | T mismatches | Correct cell and term from T and M |
|---|---:|---:|---:|---:|
| Nonzero product | 2,306 | 0 | 2,306 | 2,306 |
| Zero product | 2,217 | 0 | 0 | 0 |

These are all positions in those seven jobs. One dense job accounts for 4,096 of the trials. A missing zero addition leaves the correct arithmetic state. Keep the separate nine-bit event channel to detect a missing counter increment even when the product is zero.

## Why a match can mislead

A 1 × 4 output tile on a 4 × 4 mesh adds [1, −2, 1, −1] on the fourth advance. All other products are zero. The following runs keep every counter increment and continue through retirement.

| Cells missing an addition | Residual (T, M) | Interpretation |
|---|---|---|
| 1 | (−2, −2) | Candidate cell 1 |
| 0, 3 | (0, −3) | Only the weighted sum detects the pair |
| 0, 1, 2 | (0, 0) | Three wrong registers pass both checks |
| 0, 1, 2, 3 | (−1, −3) | Looks exactly like cell 3 alone |

Two nonzero errors at distinct cells cannot disappear from both sums in exact arithmetic. If their total is zero, the errors are x and −x. Their weighted sum is (i − j) × x, which cannot vanish. Three errors can cancel. Even with two errors a location can be ambiguous. For instance, missing +1 at cells 0 and 2 mimics a single +2 at cell 1 if that product is active. Use the full register trace to resolve ambiguous cases.

## Recording budget

For K ≤ 128 the largest legal positive register is 128 × 128² = 2,097,152. The negative extreme is −2,080,768. On a 16 × 16 mesh the positive endpoints are T = 536,870,912 and M = 32,640 × 2,097,152 = 68,451,041,280. All inputs equal to −128 reach both. The positive power-of-two endpoint would overflow a signed 30-bit total.

| Fixed-width payload at P = 16 | Bits per clock |
|---|---:|
| All 256 default 32-bit accumulators | 8,192 |
| All 256 legal sums in ordinary signed 23-bit fields | 5,888 |
| Total alone | 31 |
| Total and weighted sum | 68 |
| Both sums and event channel | 77 |

These are calculated payload widths before framing. They exclude pins, timestamps, the reference and the cost of collecting all registers. The C++ implementation uses signed 64-bit arithmetic and emits decimal text. The budget assumes legal inputs and omission faults. Arbitrary register corruption can exceed it. No reduction tree, hardware timing, power or area was measured.
