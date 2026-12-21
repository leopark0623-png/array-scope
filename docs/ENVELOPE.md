# When fewer stalls change the winner

[ArrayScope](../README.md) · [Offline heatmap](../gaps.html) · [Grouped results and witnesses](../examples/envelope.csv)

**How much input storage guarantees a strictly lower latency for the 8 × 8 array?** For the fixed job and service family below, the first budget that works is **276 bytes**. The smallest lead is seven clocks. Requiring exactly two unavailable slots on each channel would suggest 274 bytes. Letting the memory serve every read exposes three losses at that budget.

## Replay a loss

Open the extracted heatmap and select **Writes only · 274 B**. Slots 17 and 30 of the repeating 64-clock write calendar are unavailable. Reads always succeed. Both arrays write the same 1,152 two-byte beats. They reach the port at different times.

| Design | Panel storage | Staging | Always ready | Store waits | Total clocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6 × 6 | 192 B | 52 B | 1,994 | 35 | 2,029 |
| 8 × 8 | 256 B | 18 B | 1,990 | 40 | 2,030 |
| 8 × 8 | 256 B | 19 B | 1,990 | 40 | 2,030 |
| 8 × 8 | 256 B | 20 B | 1,982 | 38 | 2,020 |

Expand the tile traces. The 8 × 8 design starts with a four-clock advantage, then waits five more clocks than its competitor. Moving the slider to 275 B leaves one byte unused. Select **Writes only · 276 B** to fit one more whole beat during each of eight compute windows. That hides eight more reads and moves the stores away from two blocked edges. The margin is now nine clocks for this pair.

## Define the guarantee

Use the [synthetic 24 × 16 × 24 INT8 product](../examples/scale-24x16x24.txt), cold two-slot caches, fixed snake routes, two bytes per clock on a shared resumable port, no resets and no compute holds. The 6 × 6 design always reserves 52 staging bytes. The 8 × 8 design uses the remaining budget after two 128-byte input slots. This is input payload storage only. There are 36 versus 64 compute cells, and the model does not price control logic, output storage, physical memory granularity or clock frequency.

Each direction independently closes zero, one or two slots in a 64-clock period. Both designs see the same masks from clock zero. Absolute phase advances even when no transfer is pending. There are 1 + 64 + 2,016 = 2,081 choices per direction. The [earlier shift experiment](SHIFTS.md) constrained the spacing between the two closures. This study crosses all 2,081² pairs. Counts describe settings, with no probability distribution assumed.

| Budget | 8 × 8 wins | Ties | 6 × 6 wins | Lead of 8 × 8 in clocks |
| ---: | ---: | ---: | ---: | ---: |
| 273 B | 4,259,842 | 36,948 | 33,771 | −9 to 18 |
| 274–275 B | 4,330,528 | 30 | 3 | −1 to 24 |
| 276 B | 4,330,561 | 0 | 0 | 7 to 34 |

- With exactly two closed slots per direction, 274 B wins all 4,064,256 pairs by at least six clocks. Every loss and tie at 274 B has zero read closures and two write closures. The three losses use (17,30), (17,31) and (17,32).
- At 276 B, an always-ready read port and write closures (10,33) attain the minimum lead. The two times are 2,028 and 2,021 clocks.
- Below 256 B the two 8 × 8 input panels do not fit. From 256 through 273 B the [always-ready calculation](SCALING.md) already rules out a strict win. At most eight complete prefetch beats fit per transition. At 274 and 275 B the same nine beats fit, and the replay above rules out both. At 276 B all pairs pass.

The conclusion is limited to these two fixed implementations and this period. A different workload, cache policy, bus width or period requires a new check. All times are software predictions. The study makes no RTL or silicon timing claim.

## Why a small state table suffices

The [C++ timing model](../src/envelope.cpp) records the duration of each load and compute window by start phase and the number of reads still required. For side P, a panel takes 8P beats and compute takes 16 + 2P − 2 clocks. The first tile needs two panels. Each later tile needs one panel minus the beats prefetched for it.

Both compute windows are shorter than 64 clocks. At most two blocked edges fall inside either window. Because the staging capacity in beats never exceeds the window length, at most two planned offers can be missed. Three states encode zero, one or two missing offers, and a fourth encodes a cold start. A last-edge offer can finish after compute. Its drain advances the clock before the store. The final tile never issues a new prefetch, so it has its own transition. Store duration depends only on phase, output size and the write mask.

The [independent checker](../verify/envelope.py) materializes absolute grant lists over 2,304 clocks. It uses cumulative counts to locate each transfer and rejects a run beyond its calendar. It compares every individual time and all 27 summary rows. The reduced sweep skips the MAC datapath. Separate checks use the actual C++ mesh.

## Reproduce

From the project root, use a C++17 compiler and Python 3.

```sh
make all build/envelope
build/envelope > build/envelope.csv
cmp build/envelope.csv examples/envelope.csv
PYTHONPATH=tests python3 -B -m unittest -v test_envelope
```

Each CSV row includes the first minimum-lead witness in mask order. A slot of −1 means absent. The [tests](../tests/test_envelope.py) replay all 27 witnesses on both meshes plus 12 runs covering the three losing pairs, including 19 B of staging. They compare full traces and matrices against the independent packed-byte oracle.

For the full cross-check, allow about 83 MiB of disk space for the text log. Only the middle command needs NumPy.

```sh
build/envelope --times > build/times.txt
python3 -B verify/envelope.py build/times.txt
python3 -B verify/write_margin.py build/times.txt
```

Each log row lists the 6 × 6 time followed by the 8 × 8 times at 16, 18 and 20 staging bytes. Read masks form the outer loop, write masks the inner loop, each ordered by count then lexicographically. This gives 17,322,244 timing values. The [mesh replay](../verify/write_margin.py) checks all 8,324 runs with reads always ready against the log and a direct matrix product. The heatmap shows individual two-slot slices, while the CSV covers the complete family.
