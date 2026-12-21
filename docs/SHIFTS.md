# How a one-clock shift flips the winner

[ArrayScope](../README.md) · [Offline heatmap](../gaps.html) · [Tile replay](../examples/reversal.csv) · [All 64 shifts](../examples/shifts.csv)

At a 273 B input cap, the 8 × 8 mesh finishes two clocks ahead when writes close two slots after reads. Shift those write closures one clock later and it finishes one clock behind. Both runs use the same matrices and have exactly the same number of service opportunities per period.

Open the extracted heatmap and alternate **Shift +2** and **Shift +3**. Expand the 8 × 8 trace and compare tiles 2, 3 and 6. Tile numbers, byte offsets and clocks start at zero. End clocks are exclusive.

## The first extra store wait

Reads close at clocks 23 and 44 modulo 64. Writes close at 25 and 46 for +2, or 26 and 47 for +3. At clock **602**, the first store of tile 2 is ready to issue. Since 602 modulo 64 is 26, the +3 run must keep the same two bytes at the same offset until acceptance.

| Clock | +2 output offset | +2 bytes | +2 status | +3 output offset | +3 bytes | +3 status |
| ---: | ---: | --- | --- | ---: | --- | --- |
| 602 | 0 | 78 05 | accepted | 0 | 78 05 | held |
| 603 | 2 | 00 00 | accepted | 0 | 78 05 | accepted |

The delay propagates because the service calendar keeps running. Tile 3 begins at 735 instead of 734. Its load now includes a blocked read at 791. A second extra demand wait occurs on tile 6 at 1452. Both clocks would have fallen inside compute, where spare prefetch time could absorb them. The smaller array still takes 2,055 clocks.

| Side | Shift | Clean | Demand waits | Missed early beats | Drain | Store waits | Total |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | +2 | 1,994 | 13 | 12 | 0 | 36 | 2,055 |
| 8 | +2 | 1,998 | 18 | 0 | 0 | 37 | 2,053 |
| 6 | +3 | 1,994 | 13 | 12 | 0 | 36 | 2,055 |
| 8 | +3 | 1,998 | 20 | 0 | 0 | 38 | 2,056 |

## How often can this happen in the model?

Use the [same synthetic INT8 job](../examples/scale-24x16x24.txt), two-byte shared port, snake order, cold two-slot cache and [input accounting](HOLES.md) throughout. For each of the 2,016 distinct read pairs, rotate the pair by 0 through 63 positions for writes, wrapping modulo 64. Both meshes see the same read and write calendars. Each table row counts 129,024 parameter settings.

| Input cap | Stage on 8 × 8 | 8 × 8 wins | Ties | 6 × 6 wins | 8 × 8 lead in clocks |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 270 B | 14 B | 9,252 | 9,051 | 110,721 | −10 to 8 |
| 273 B | 16 B usable | 128,940 | 79 | 5 | −1 to 18 |
| 274 B | 18 B | 129,024 | 0 | 0 | 6 to 24 |

The 6 × 6 reference always uses 52 B of staging. At 273 B the larger mesh can hold eight whole two-byte beats with one byte left over. It wins every aligned case. Its five losses occur at +3 for (23,44), (31,44), (31,52), at +57 for (43,56) and at +58 for (43,60). Each loss is one clock. If the sign of the lead matters, even a single rare counterexample matters.

[Independent mask results](ENVELOPE.md) cover zero to two closures per direction. This sweep preserves the spacing between closures. It excludes independently chosen write spacing. Pairs separated by 32 clocks repeat the same write pattern after 32 shifts. The counts include both parameter settings and imply no probabilities. Clock totals describe a software model with no compute holds or resets. They give no hardware timing, power or area estimates.

## Reproduce

From the project root with a C++17 compiler, Python 3 and Node.js, run the short check first.

```sh
make all build/holes
python3 -B examples/shifts.py --replay --check
PYTHONPATH=tests python3 -B -m unittest -v test_shifts
```

Omit the final flag on the replay command to print all 50 tile rows. The [trace tests](../tests/test_shifts.py) check the entire matrix, metadata and every edge on 48 runs against an independent packed-byte reference. They also reject a corrupted store-wait counter.

For the complete comparison run the following commands. The logs stay under the build directory.

```sh
mkdir -p build/rotations
for d in $(seq 0 63)
do
  build/holes --shift "$d" < examples/scale-24x16x24.txt > "build/rotations/$d.txt" || exit 1
done
python3 -B examples/shifts.py --logs build/rotations --check
build/holes < examples/scale-24x16x24.txt > build/holes.log
node tests/gaps.cjs build/holes.log build/rotations
```

The [batch driver](../tests/holes.cpp) checks all 516,096 products against a direct triple loop and checks traffic. It reuses the smaller design's result across the three comparisons. The [event model](../examples/shifts.py) jumps to the required grant on each calendar. The browser walks individual clocks. Each checks elapsed time, total blocked attempts, drain duration, bytes prefetched and store waits against every batch record. The grouped CSV stores sums, extrema and the first pair with the smallest lead for each shift and stage. The full batch is optional. The standard suite replays +3 in C++ and checks all shifts in the browser against the grouped CSV.
