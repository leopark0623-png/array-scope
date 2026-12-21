# When 36 cells beat 64

[ArrayScope](../README.md) · [Offline design lab](../scaling.html) · [Sizing code](../scaling.py) · [C++ replay script](../examples/scale_study.py)

A 24 × 16 matrix times a 16 × 24 matrix needs 9,216 signed multiply-accumulates (MACs). At two bytes per clock with a **256-byte input budget**, an 8 × 8 mesh reads 352 fewer bytes and spends 146 fewer clocks computing. It still finishes **68 clocks later**. A 6 × 6 mesh can use the space left over from its smaller panels to overlap reads with computation.

![The 6 by 6 design wins by four clocks at 273 bytes. The 8 by 8 design wins by four at 274 bytes.](crossover.svg)

Open the lab from the extracted ZIP. Press **+1** at 273 B. Then try 4 B/clock or the 17 × 16 × 23 workload. Changing the port width changes the placement of whole beats. Changing the shape introduces partially occupied tiles. The chart compares two meshes, while the table includes every side length that fits.

## Account for every clock

Start with an empty cache, an always-ready [resumable shared port](MODEL.md#resumable-port), no holds and a snake route. The input payload budget covers L cache slots of P × K bytes each plus S bytes of one-tile staging. Each slot can hold a full panel even when its actual tile is clipped. Only accepted bytes count as traffic. The chosen allocation can leave budget unused.

| Side P | Budget B | Cache + stage B | Read B | Read clocks hidden / total | Exposed reads | Compute | Write | Total clocks |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 256–274 | 192 + 52 | 1,632 | 390 / 816 | 426 | 416 | 1,152 | 1,994 |
| 8 | 256 | 256 + 0 | 1,280 | 0 / 640 | 640 | 270 | 1,152 | 2,062 |
| 8 | 273 | 256 + 16 | 1,280 | 64 / 640 | 576 | 270 | 1,152 | 1,998 |
| 8 | 274 | 256 + 18 | 1,280 | 72 / 640 | 568 | 270 | 1,152 | 1,990 |

At 256 B the smaller mesh delivers **4.62 MACs/clock** at **12.84%** PE use. The larger delivers **4.47 MACs/clock** at **6.98%**. This compares latency and useful work per available cell slot. Each side needs its own multiplier count and local registers.

### Why the crossover is exact for this pair

1. Both meshes tile the output exactly. In this budget range neither fits three cache slots. After each tile the cache holds precisely its row and column panels. A distinct output tile must change at least one. A snake route changes exactly one, so for T tiles it reads T + 1 panels including the two cold reads.
2. Every transition has the same window D = K + 2P − 2 and equal panel lengths. At width two, at most min(D, floor(S / 2), PK / 2) beats of the required panel fit before the store. All panels here have even lengths. A second miss could only add work. The snake route attains the resulting lower bound for any tile permutation under these assumptions.
3. For P = 6, D = 26. The 15 transitions hide 15 × 26 = 390 reads once 52 staging bytes fit. For P = 8, D = 30. At 273 B, 17 bytes remain after cache allocation. Only eight complete beats fit. At 274 B nine fit. Across eight transitions this saves eight clocks. Both meshes write 2,304 bytes.

The crossover concerns latency. At 274 B, P = 6 still delivers more useful work per cell. A higher bandwidth also changes the tradeoff. At 256 B and 8 B/clock, P = 8 finishes in 718 clocks and P = 6 takes 788.

## Search all byte budgets in one pass per route

The [profiler](../scaling.py) optimizes each side independently. It searches row, column and snake routes, 2–128 slots and 0–4,096 staging bytes. For a given budget it minimizes clocks, then allocated bytes, input traffic, slot count and the route name in alphabetical order. It returns an empty list when no design fits. It does not optimize arbitrary paths on clipped tiles.

- A stack of most recently touched tags gives both panel ranks **before** either lookup. Once the pair is promoted, its tags are the most recent two. All smaller legal caches are prefixes of that stack by induction. Cache sizes between successive ranks have identical misses. Retain two slots and each feasible rank where a miss turns into a hit.
- Group identical rank pairs, panel lengths and preceding compute windows. For each group, pack missed A then B beats, including short tails. Add the group count to a histogram at each cumulative byte offset reached inside the preceding window. With an always-ready port, every reached offset saves one read clock per occurrence as soon as that much stage space fits. The prefix sum gives hidden clocks for every byte budget.
- Charge output writes separately per tile, rounding each transfer up. Remove allocations that fail to improve the best latency at smaller sizes. Periodic stalls or backpressure would require accounting for absolute service phase and pending offers.

### Where the idle cells went

During the K + h + w − 2 compute clocks of an h × w tile, cells outside the rectangle lose (P² − hw)(K + h + w − 2) slots. Inside, each cell performs K MACs and loses h + w − 2 slots to wavefront fill and drain. Exposed reads and writes occupy the whole array. Adding these three losses to MKN must equal P² times total clocks. The replay counts active cells independently at each recorded step using 0 ≤ step − row − column < K.

## Reproduce from the project root

```sh
make all
python3 -B scaling.py 24 16 24 2 273
python3 -B scaling.py 24 16 24 2 274
build/arrayscope --resume 1 --size 8 --cache 2 --stage 18 --bandwidth 2 --order snake < examples/scale-24x16x24.txt
python3 -B examples/scale_study.py
PYTHONPATH=tests python3 -B -m unittest -v test_scaling
node tests/scaling.cjs
```

The sizing arguments are M, K, N, bytes per clock and input budget in bytes. The replay script checks [full tiles](../examples/scale-24x16x24.txt) and [clipped tiles](../examples/scale-17x16x23.txt) across six bus widths and budgets 256–320 B. It reuses a point across budgets while its optimal allocation stays unchanged. It checks **687 points and 1,362,043 simulated clocks** against the compiled model, including every result matrix and the cycle and slot breakdown. The [viewer tests](../tests/scaling.cjs) cover 780 selections. The [independent tests](../tests/test_scaling.py) enumerate 639 route and allocation combinations on six smaller examples using a byte-level service calendar and compare winners at every budget. They also replay three choices on each of 48 seeded cases.

These are synthetic model results. The input budget excludes output memory, tags, control, interconnect and PE state. Equal clock duration, zero-cost remapping and a stable transfer source are assumptions. Area, power, achievable frequency and RTL timing remain unmeasured.
