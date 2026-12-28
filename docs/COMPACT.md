# Diagnose the first run with 36 bits per clock

[ArrayScope](../README.md) · [Compare two executions](../compact.html) · [Previous three-sum study](PAIR_FAULTS.md)

A rerun can show the same symptoms at a different location. On a row of products [1, 3, 3, 1, 0], skipping additions at cells 0 and 2 or cells 1 and 3 leaves the same three exact sums. Sampling cell 0 on a second run identifies that run's pair. What evidence should we keep from the original edge?

## Reproduce the switched fault

From the project root, use a C++17 compiler, Python 3 and Node.js.

```sh
make compact-check
build/replay 5 --compact < examples/compact-pins.txt > build/clean36.txt
python3 -B -m verify.compact 5 examples/compact-pins.txt build/clean36.txt
python3 -B -m verify.compact 5 examples/compact-pins.txt examples/compact-first.txt
python3 -B -m verify.compact 5 examples/compact-pins.txt examples/compact-switched.txt
```

The clean capture exits 0. Run the last two commands individually. Each deliberately exits 1. Invalid input exits 2. The first difference occurs at clock 6, advance 5. The hold at clock 7 preserves the fault. Six mismatching clocks reflect a single injection. For a self-contained lab, choose a new filename and run `python3 -B examples/compact.py --page build/compact.html`.

| Same [inputs](../examples/compact-pins.txt) | Exact sums | Four recorded residues | Word | Missing cells |
|---|---|---|---|---|
| Clean | 8, 12, 24 | 8, 12, 24, 54 | 1b0601808 | None |
| [First](../examples/compact-first.txt) | 4, 6, 12 | 4, 6, 12, 30 | 0f0300c04 | 0 and 2 |
| [Switched](../examples/compact-switched.txt) | 4, 6, 12 | 4, 6, 12, 24 | 0c0300c04 | 1 and 3 |

In the lab, switch between **Same pair** and **Switched pair**. Both second executions fit the original three sums. The selected probe reports whether cell 0 changed on the rerun. An unchanged sum at that cell means the addition of +1 was omitted. A changed sum points to the other pair. Neither outcome proves the original fault repeated. **Fault disappears** and **Changed sums** show when a replay can be rejected immediately.

## Where the 36 bits come from

For physical side P, index each cell by i = row × P + column. The [C++ sampler](../src/compact.hpp) reads post-edge signed accumulators Sᵢ. It records the remainders of Σ Sᵢ, Σ i Sᵢ, Σ i² Sᵢ and Σ i³ Sᵢ on division by 257. Each field is in 0…256 and occupies nine bits. The total is four fields × nine bits. The first field occupies the low bits. Each clock is nine lowercase hexadecimal digits followed by LF or CRLF. The decoder rejects unused field codes and missing or extra samples. Reset yields zero, and holds repeat the word.

The [checker](../verify/compact.py) uses independent dot-product prefixes. It subtracts observed from expected modulo 257. At the first differing advance, a nonzero scheduled product x at index i would contribute (x, ix, i²x, i³x) modulo 257. For each contribution the checker looks up its missing complement among earlier cells. This costs expected linear time and linear storage in the active population. The [study](../examples/compact.py) also enumerates every single and pair without that lookup to check uniqueness. The result is a candidate under the fault model.

### Why 257 works

* It is prime and exceeds every physical cell index from 0 through 255. Distinct cells retain distinct indices.
* Every nonzero signed INT8 operand has magnitude at most 128. Neither factor can be divisible by 257, so a nonzero product cannot disappear under this reduction. In contrast, a remainder modulo 256 would lose 16 × 16 entirely.
* Suppose two different sets of at most two omitted nonzero additions gave identical readings. Subtract them and cancel common cells. At most four distinct positions remain. For m remaining positions the first m equations have a Vandermonde matrix with determinant equal, up to sign, to the product of all pairwise index differences. No factor vanishes modulo 257. Thus all remaining coefficients must be zero, contradicting a nonempty difference.

This also explains why a fourth position weight can give more diagnostic information than three exact sums. The argument needs correct scheduled operands, a clean pre-edge state and at most one product per cell per advance. Product magnitudes come from the supplied pins. The 36 bits alone cannot reconstruct a matrix.

## Controlled comparison

The [fault harness](../tests/pair_faults.cpp) compiles against a temporary mesh with selected additions gated. Counts and operand propagation remain active. For each 16 × 16 job, depth 31, every cell is active on advance 31. Each of the 32,640 unordered pairs branches from the same clean pre-edge state. The driver checks each sum and count and reads the actual positions whose sums did not change. Wide trials stop on that edge. The small lab runs all 32 masks for each of three product patterns through retirement.

| Synthetic job | Three exact sums, unique | Four residues, unique | Three-sum ambiguities |
|---|---:|---:|---:|
| Uniform +1 | 32,640 | 32,640 | 0 |
| Mixed | 31,402 | 32,640 | 1,238 |
| Signed extremes | 32,576 | 32,640 | 64 |

Mixed repeats [1, 3, 3, 1, −2, 2, −1, 4]. Signed extremes multiplies −128 by the repeating sequence [−128, 127, −3, 47, 2, −17, 8, −1]. Sequences use physical row order. These are exhaustive pairs on three particular edges, with no probabilistic coverage claim.

For all 1,302 ambiguous injections the study pairs the original record with the same fault, its indistinguishable alternative and a clean trace. One selected bit distinguishes the two candidate pairs on the execution being probed. If the pair switches, attributing the rerun's location to the original fails in every such control.

| Observation | Payload | Tradeoff |
|---|---:|---|
| Three exact sums | 113 bits/clock | Retains magnitudes, some pairs remain ambiguous |
| Rerun with selected cell | Original 113 bits/clock plus 113 bits/clock on a repeat and one selected change bit at the target edge | Requires another execution and reliable repeatability |
| Four residues | 36 bits/clock | Identifies the original pair within the model, loses absolute magnitudes |

The reduction is 77 bits per clock, about 68%. These calculated widths omit framing, inputs, synchronization and collection logic. Text files use more space. A second execution has additional compute cost. No hardware area, timing, power or physical bandwidth was measured.

## Counterexamples to broader claims

* **Three mimic two.** On [1, −4, 6, 4, −1], missing the first three products looks exactly like missing the last two. The inferred pair is wrong for the first run.
* **Five disappear.** On [1, −4, 6, −4, 1], all four weighted sums of the five products vanish. Missing every addition is indistinguishable from clean operation.
* An arbitrary register error of 257 can be invisible. Missing an addition of zero has no arithmetic effect. Retain [product counters](MAC_LOSS.md) for lost events and full register traces for diagnosis outside the model.
