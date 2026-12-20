# Scheduling a port with periodic backpressure

[ArrayScope](../README.md) · [Four recorded runs](../phase.html) · [Search code](../phase.py) · [Sweep](../examples/phase.csv)

A cache can tell us which operands need fetching. It cannot tell us whether an offered byte will clear the port before writeback. This experiment searches over permutations of output tiles for one cold job with a known periodic memory service pattern.

## Reproduce the reversal

From the project directory, build the model, search all orders, then replay a deliberately suboptimal path that exposes the timing problem.

```sh
make all
python3 phase.py 3 2 5 --size 2 --bandwidth 1 --stage 4 --read-ready 101
./build/arrayscope --resume 1 --size 2 --bandwidth 1 --stage 4 --read-ready 101 \
  --trace 1 --path 3,4,5,0,1,2 < examples/3x2x5.txt > build/phase.json
python3 -c 'import json; r=json.load(open("build/phase.json")); print(r["stats"], r["trace"][53])'
make check
```

The [input](../examples/3x2x5.txt) multiplies a 3×2 matrix by a 2×5 matrix. The six tiles are numbered left to right, first the top row (0, 1, 2), then the bottom row (3, 4, 5). In a C++ trace, `tile` indexes the path. The viewer translates that position back to a tile ID.

Inspect the instant tile 0 starts computing. The two cache slots hold A0 and B0 in that order, the input count is 20 bytes, and the stage is empty. The same two tiles remain. Clocks start at zero. The table gives **total elapsed clocks**, including the prefix.

| Path through tile 0 | First MAC of tile 0 | Then 1 → 2 | Then 2 → 1 |
| --- | ---: | ---: | ---: |
| 3 → 5 → 4 → 0 | 48 | **100** | 101 |
| 3 → 4 → 5 → 0 | 49 | 103 | **102** |

The four remaining compute clocks of tile 0 admit three bytes at clocks 48, 50 and 51 for the first prefix. In the second prefix only clocks 50 and 51 accept bytes. For tile 1, a four-byte panel, the next offer sticks at 52. It must drain at 53 before the 16 output bytes can use the port. The fourth input byte then waits at 70 and transfers at 71. Tile 2 needs just two bytes, so that initial drain disappears if it goes first.

All four routes read 26 bytes and produce the same matrix. The example disproves a phase-independent choice of best suffix. It does not establish a global loss for every algorithm that ignores phase. Across all 720 routes the optimum is **92 clocks, 20 bytes** with 3 → 0 → 2 → 1 → 4 → 5. Row order takes 99 clocks.

## Compute one transition without ticking the mesh

1. At the first compute clock t, the two newest tags identify the current tile. Its dimensions determine its window W, including configured holds. The first possible store clock is E = t + W.
2. Look ahead by one tile. Count missing bytes for A and B from the cache before updating the pinned pair. Each panel has its own final beat. Admit the longest prefix of whole beats that fits the stage, counting a short tail at its actual length. Never skip a blocked A beat to admit B.
3. For a mask, R(x) counts ready clocks strictly before x. Split x into complete periods and a prefix. The maximum offers issued in the window is **1 + R(E−1) − R(t)**. The first offer can issue immediately. Each acceptance through E−2 enables one more offer. Clamp by stage fit and available beats.
4. To service b positive beats from t, select ready edge number R(t) + b − 1 (zero-based), then add one. Precomputed positions of ones make selection constant time. Zero beats leave t unchanged. Start stores at the later of E and the end of issued reads. Finish the current tile’s writes on the write calendar, then finish demand reads on the read calendar. The result is the next tile’s first compute clock.

The root has demand reads only. After the last tile there is no prefetch. The last accepted output ends the job. This uses the [resumable port contract](MODEL.md), with no resets, replacement jobs, separate commit, voluntary delays or changing masks.

## Which histories can merge?

At a given depth, key each state by the remaining tile mask, the ordered cache tags and the clock modulo the least common multiple of both mask lengths. The current tile is implicit in the newest A and B tags. All demand transfers have completed at the boundary. Identical keys have identical future service opportunities up to a shift of whole periods. Applying the same next tile therefore preserves that shift, the cache update and incremental traffic. Induction extends this to any suffix.

Within a key, retain the earliest clock, then the fewest bytes read, then the lexicographically smallest path. This gives an exact reference through eight tiles. The limit bounds search cost. The full space can still grow factorially when distinct cache histories rarely merge.

## Trading search effort for schedule quality

```sh
python3 phase.py 5 7 10 --bandwidth 5 --stage 24 --read-ready 10110 --write-ready 101
python3 phase.py 32 7 64 --bandwidth 5 --stage 24 --read-ready 10110 --write-ready 101 --beam 16
```

The beam keeps up to 64 candidates per depth for jobs of up to 128 tiles. Rank candidates by elapsed clocks plus outstanding compute and ideal store time. This optimistic estimate omits future waits and reads. At the last depth use actual finish times. After pruning, compare the surviving route with row, column and snake order. The JSON reports both the raw search and the selected result. Only unpruned search establishes optimality.

All [24 sweep rows](../examples/phase.csv) use a 4×4 array, two panel slots, 24 staged bytes, five bytes per beat, read mask 10110, write mask 101 and no injected compute holds. Each distinct candidate reported for a shape is replayed in C++ and checked against a Python integer matrix product.

| 5×7×10 search | Transitions | Peak distinct candidates before pruning | Selected clocks | Input bytes |
| --- | ---: | ---: | ---: | ---: |
| Exact | 1,202 | 253 | 147 | 126 |
| Width 1 | 21 | 6 | 150 | 140 |
| Width 4 | 66 | 20 | 148 | 126 |
| Width 16 | 196 | 52 | 147 | 154 |

Row, column and snake take 159, 166 and 154 clocks. Width 16 matches the best latency while fetching **28 extra bytes**. On 15×7×16, width 1 returns 556 clocks before fallback to snake at 553. Width 16 reaches 552. At 128 tiles all three widths tie snake at 4,497 clocks. A wider search need not improve a route.

Transitions count extensions before merging and exclude the three fixed-route evaluations. Peak candidates count unique entries in a single new layer, before pruning. A planner stores keys, scores and paths, with old and new layers briefly coexisting. These counts describe algorithmic work and storage pressure. They do not measure host runtime, hardware resources or physical memory use.

## Independent checks

[The exhaustive driver](../tests/enumerate.cpp) invokes the C++ stream, mesh and sink for every permutation and checks every output against a direct dot product. [Python tests](../tests/test_phase.py) match both counters for each path and compare the lexicographic optimum over five six-tile cases and one eight-tile case (43,920 replays). Another 48 seeded CLI jobs cover partial beats, irregular masks and different cache sizes. The [viewer test](../tests/phase.cjs) exercises all 54 aligned offsets and both drain shortcuts. All examples are synthetic software simulations. No RTL or device measurements are implied.
