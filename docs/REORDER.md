# How a deeper buffer delays the last read

[ArrayScope](../README.md) · [Replay four workloads](../reorder.html) · [896 matched cases](../examples/reorder.csv) · [C++ model](../src/late.cpp) · [Python reference](../verify/reorder.py)

A systolic array needs operand diagonals in order. Memory can deliver a younger read before an older one. We reserve a slot **when issuing** a read, so a missing head can always return even if every younger read has already arrived. The mesh accepts at most one diagonal per clock. The cost of extra concurrency is storage and contention at the single return port.

## Reproduce the slowdown

Extract the project ZIP and open `reorder.html`. Leave the slider at clock 14 and alternate between two and four slots. Each slot shows the diagonal and its original issue clock. The trace records state after the edge. The same signed 2 × 6 by 6 × 2 multiply returns **[[89, 31], [−6, −31]]** in both runs.

With the [contention input](../examples/reorder-contention.txt) the return port accepts one packet every third clock. D0 through D6 have delays 1, 1, 6, 1, 1, 1, 6. D2 issues at 2 and becomes eligible at 8 in both runs. A held response cannot be displaced.

| Clock | Two slots | Four slots |
|---:|---|---|
| 8 | Accept D3 | Accept D3 |
| 11 | Accept and consume D2, issue D4 | Accept D4 while D2 waits |
| 14 | Consume D4, issue D6 | Accept D5, still waiting for D2 |
| 17 | Consume D5 | Consume D2, issue D6 |
| 20 | Consume D6 | Consume buffered D5 |
| 23 | Already finished | Consume D6 |

The four-slot schedule issues D4 and D5 at clocks 4 and 5. Both become eligible before D2. These younger reads occupy two service opportunities and pin their reservations. The final read starts three clocks later. One empty wavefront step after D6 brings the total to **22 versus 25 clocks** including clock zero.

## Performance and storage

The [generator](../examples/reorder_study.py) enumerates all 128 assignments of one or six cycles to seven diagonals and all seven nonzero three-bit return masks. Every combination has equal weight. It compares four depths, for **3,584 runs**. The mesh is always enabled and there are no resets in this sweep. CSV masks start with an `m` to preserve leading zeros.

| Slots | Ring payload | Mean clocks | Worst clocks | All delays 6, port always ready | Contention input |
|---:|---:|---:|---:|---:|---:|
| 1 | 4 B | 30.25 | 46 | 44 | 28 |
| 2 | 8 B | 22.75 | 31 | 26 | 22 |
| 3 | 12 B | 20.36 | 29 | 20 | 25 |
| 4 | 16 B | 19.43 | 29 | 16 | 25 |

Four slots beat two in 729 cases, tie in 139 and lose in 28. These counts describe the enumerated inputs only. The [paused mesh](../examples/reorder-blocked.txt) uses an independent enable every eighth clock. All four depths take 64 clocks in that example.

A slot holds up to 2D INT8 values for a D × D mesh. The ring budget excludes valid bits, addresses, counters, routing and external memory. A response identifies its physical slot and job tag. With b tag bits and depth R, up to R × 2^b requests can be outstanding across generations. Each live generation has at most R distinct slots. Accepted data moves from flight to the ring. A reset can invalidate filled slots but leaves memory-owned requests live. Peak occupancy is sampled after each edge.

For an independent timing check with constant latency L, no reset and both masks always ready, issue clock for diagonal i is

`floor(i / R) × max(L, R) + (i mod R)`.

Each group must wait for both the issue port and the return of its first credit. Each input retires L clocks after issue. The tests check all issue and retirement edges for 32 depth and latency pairs, including L = 64.

## Why a single cleared slot is insufficient

Select **Reset and reuse**. The [small input](../examples/reorder-reuse.txt) uses two slots and zero tag bits. The old job issues at 0 and 1. Reset at 2 clears both local slots. Memory still owes two replies, due at 3 and 6. The correct design waits through clock 5 and starts the replacement on the second discard at 6.

The [fault test](../tests/test_reorder.py) builds an isolated copy that checks only slot zero before reusing the tag. It issues at 3. At 6 it consumes the old second product, computing `7 × (−2) + 3 × 5 = 1`. The correct result at 9 is `7 × (−2) + (−8) × 6 = −62`. The independent checker rejects the bad issue at clock 3, before the arithmetic diverges.

## Commands

Use the [project toolchain](../README.md) from the extracted directory.

```sh
make
build/late --window 2 1 < examples/reorder-contention.txt > build/two.json
build/late --window 4 1 < examples/reorder-contention.txt > build/four.json
build/late --window 4 00000001 < examples/reorder-blocked.txt > build/paused.json
build/late --window 2 1 < examples/reorder-reuse.txt > build/reset.json
python3 -B -m unittest discover -s tests -p test_reorder.py -v
python3 -B examples/reorder_study.py --check
node tests/reorder.cjs
```

## Interface and limits

`build/late --window R MESH_READY` accepts R from 1 through 4. Use the [original format](LATE.md#interface-and-ordering) with each job's delay replaced by 1–64 comma-separated delays of 1–64 clocks each. Index delays by diagonal starting at zero on every job. Both the header return mask and the separate mesh mask repeat from absolute clock zero, including resets. Each mask is 1–64 binary digits with at least one enabled clock. Running without flags preserves the original input and trace.

1. Reset has priority over every transfer. A due offer can still be observed on the reset edge. Otherwise the port selects the earliest due packet, breaking ties by issue order. A ready stale reply is discarded. A matching one fills its slot.
2. An enabled mesh consumes only the next diagonal, including a head that arrived this clock. It advances through the final empty steps under the same enable mask.
3. Issue at most once, reusing a just-freed slot if possible. Before starting a new job, wait until **all** older packets carrying its tag have left memory. Once started, the job owns the tag until the next reset.

Trace fields extend the original JSON. `slot` identifies the offered physical slot. `retire` gives the issue clock consumed by the mesh. Missing values are −1. A `ring` entry is [issue clock, filled bit]. `gap` marks a missing head with younger data ready after service, regardless of mesh enable. `gap_clocks` counts these observations, so they can overlap disabled clocks. `overtakes` counts arrivals while a different head is missing. `buffered_peak` counts filled slots and `resident_peak` counts filled plus in-flight packets at their respective peaks.

The Python reference uses full generation and diagonal identities, an unbounded issue history and a priority queue. It projects reservations onto slots only for trace comparison and checks every cell against [matrix prefix sums](../verify/edges.py). The offline viewer replays selected captures. The [viewer test](../tests/reorder.cjs) compares all 500 displayed clocks against fresh C++ output.

This is a preloaded single-tile experiment with a synchronous reset. The [multi-tile model](RETURN_PATH.md) still allows one current read per job. The study does not include panel traffic, writeback, RTL equivalence, synthesis or physical measurements.
