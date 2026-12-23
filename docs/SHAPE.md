# When four linear bank layouts all fail

For a 5 × 17 times 17 × 5 signed multiply, each linear layout needs **257 packets for 510 bytes**. Rotating selected words of A reduces that to **161 packets for the same 510 bytes**. Publication moves from 642 to 404 simulated clocks. With a single queue entry and a reset, a smaller example goes the other way.

![Seven reduction lengths where adaptive rotation reduces aggregate clocks. At K = 17 the total falls from 11,071 to 6,771.](../examples/shape.svg)

## Run the two comparisons

From the extracted [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), use Make, C++17 and Python 3.10+. The four `end` records give the publication clock count followed by the signed output in row-major order. Each pair must agree on every output.

```sh
make build/watch
build/watch <<'CASES'
2 2 1 0 1 pool double 20 1 11 1 greedy 0 2 extra 9 mesh shift 0 overlap 2 4 shape 5 17 5 0
2 2 1 0 1 pool double 20 1 11 1 greedy 0 2 extra 9 mesh shift 0 overlap 2 4 shape 5 17 5 auto
2 37 0111111 4 20 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift -1 overlap 1 2 shape 2 5 2 0
2 37 0111111 4 20 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift -1 overlap 1 2 shape 2 5 2 auto
CASES
python3 -B -m unittest discover -s tests -p test_shape.py -v
python3 -B examples/shape_study.py --check
```

Append `shape M K N S` after the [finite link mode, depth and bytes per clock](REGISTERED.md). The watch probe accepts M and N from 1 through 6, K from 2 through 32 and S in `0 1 2 3 auto`. Omitting the suffix keeps the original 3 × 8 × 3 workload and plain layout. Keep both resets before publication. A smaller job may already have finished by the second reset.

Generation g starts at zero and advances on each reset. The dimensions stay fixed. For zero-based indices, A[i,q] is `(53*i + 37*q + g) % 256 - 128` and B[q,j] is `127 - (61*j + 19*q + g) % 256`. Only g = 2 publishes. These synthetic operands let a second implementation reconstruct the result and the bus activity from one input line.

## Why a word rotation works

Each operand has four independent byte banks. Each bank supplies one byte per read round. On a full 2 × 2 tile, the second row of A starts one clock behind the first. An interior wave q therefore reads offsets q and K + q − 1. The B lanes read adjacent addresses in reverse order, so they use different banks.

The linear bank function for A is `(x + S * floor(x/4)) % 4`. At K = 17 the two offsets differ by 16 bytes, or four whole words. The bank difference is `(16 + 4*S) % 4`, always zero. Each of six two-row tiles needs 16 extra reads. The three single-row tiles never split.

For `auto`, keep the low two address bits as the bank unless the stride d = K − 1 is divisible by four. In that case choose the lowest set bit of d. Add the value of that bit in x to the bank, modulo four. Adding d flips that bit because d is an odd multiple of its place value. The two reads now reach distinct banks. The bit is constant within an aligned four-byte word, so the rotation is a permutation and needs no padding. A hardware implementation would need matching placement on writes and a selectable rotation on reads. This study assigns no area or timing cost to those circuits.

## Account for every clock

The [controls](../examples/shape_controls.csv) vary response width separately from panel loading. For the 5 × 17 × 5 pair at four bytes per clock, both runs use two queue entries and [overlapping grants](REGISTERED.md).

| Clocks through publication | Plain | Adaptive |
|---|---:|---:|
| Reset prefix, loads, local flushes, stores and publication | 110 | 110 |
| Packet issues | 257 | 161 |
| Credit waits | 1 | 1 |
| ID reuse waits | 256 | 114 |
| Address and queue waits | 0 | 0 |
| Drain after each tile's last issue | 18 | 18 |
| Total | **642** | **404** |

The 238-clock saving combines 96 fewer issues with 142 fewer ID reuse waits. At one byte per clock the saving shrinks to 96 clocks (738 to 642). Larger packets can hold the link longer.

For a tile of height h and width w, count K + max(h,w) − 1 waves plus any split rounds. Each tile delivers K(h + w) bytes. Walk the tiles in alternating directions across row bands. Load each changed panel separately at four bytes per clock, rounding up. After the last issue, count until the final in-order collection, then add min(h,w) − 1 local flush clocks and h×w stores. Include one final publication clock. The [study](../examples/shape_study.py) checks per-tile counts against captured responses, accumulates rank-one products and checks packet conservation. The [Python reference](../verify/watch.py) predicts each bus event independently and computes signed dot products.

## A case where fewer packets take longer

In the last two commands the single-entry link transfers two bytes per clock. The final job needs 20 bytes in both runs. It uses ten packets with plain banking and six with rotation, yet publication moves from **59 to 83 clocks**.

1. The read issued at clock 16 carries a single spill byte in the plain layout. It finishes at 18. With rotation it carries four bytes and finishes at 19.
2. The next issue moves from 18 to 19, landing inside the slow window. Reset at 20 cancels it in both runs. The obsolete response releases the slot at 22 in the plain run and 58 in the rotated run.
3. The first new collection moves from 29 to 60. Queue waits increase from 14 to 42. The extra 28 waits exceed the four saved issues by 24 clocks.

## Scope of the comparison

The [sweep](../examples/shape.csv) pairs 1,116 shapes across five layouts for 5,580 traces. It fixes two entries, four bytes per clock, overlapping grants, an always-ready sink, delay 2, shift 0 and resets at clocks 0 and 1 before any reads. Against S = 0, adaptive rotation saves 12,096 packets and **10.66% of aggregate clocks** (248,182 to 221,727). It wins on 210 shapes and ties on 906. The `linear_best` column sums the lowest split count per shape across the four linear layouts. All 1,728 remaining splits occur at K = 17.

These are cycle-model results for a 2 × 2 mesh. The sweep excludes the separate slow-window counterexample. The sweep uses generated operands. The [explicit input driver](OPERANDS.md) accepts custom signed matrices. RTL equivalence, synthesis cost, achievable frequency and physical memory timing remain open.
