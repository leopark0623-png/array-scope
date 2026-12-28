# When a signed multiply fault cancels

[Offline replay](../masked.html) · [Input matrices](../examples/masked_job.txt) · [Reproducer](../examples/masked.py) · [ArrayScope](../README.md)

A checker that only compares the final matrix would accept this run. All 25 outputs of a synthetic 5 × 9 by 9 × 5 product match, yet 25 of 549 processing element (PE) samples differ. The experiment injects one signedness error into temporary C++ builds and finds the shortest ordered subset of depth terms that still hides it on the entire affected tile.

![Accumulator values on the clipped corner tile](../examples/masked.svg)

## Three steps through the replay

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `masked.html` locally with the examples directory intact. The page uses recorded software results.

1. **Original** opens on the first mismatch. Step forward once. The accumulator stays wrong through a hold. Select **Final edge** to see all four active cells agree.
2. **False lead** keeps depth indices 1 and 2. At the last edge, the first cell agrees and the other three fail. Select each cell for its accumulator history.
3. **Shortest** keeps 1, 4 and 6. The first multiply diverges by 512 again. All four cells finish correctly for this smaller input. Toggle the depth indices below the chart to explore all 256 recorded subsets.

## Reproduce and inspect

From the project root with a C++17 compiler, Make, Python 3 and Node.js, run the following commands. The page command needs a new output path.

```sh
make masked-check
python3 -B examples/masked.py --page build/masked.html
python3 -B -m verify.replay 3 examples/masked-pins.txt
```

The last command drives the six-edge [packed stimulus](../examples/masked-pins.txt) through the clean C++ replay and compares it with Python. Expect zero mismatches in 54 samples. Run this negative control separately. It intentionally exits 1 and reports four mismatches, starting at local clock 1.

```sh
python3 -B verify/edges.py examples/masked-case.json --compare examples/masked-observed.csv
```

The [reduced case](../examples/masked-case.json) and [injected CSV](../examples/masked-observed.csv) follow the [edge contract](EDGES.md). The [prefix witness](../examples/masked-witness.json) instead preserves all epochs through the original failure. It stops before cancellation. Replaying the prefix on the temporary faulty probe must reproduce its complete first discrepancy.

## One event on three clocks

The C++ stream uses a 3 × 3 mesh, snake traversal, two cache slots, a four-byte port and a twelve-byte staging budget. Read readiness repeats 101 and write readiness repeats 001. The complete job takes 159 model clocks. The bottom-right tile starts at C[3,3] and occupies just two rows and two columns.

| Clock domain | First mismatch | What it counts |
|---|---:|---|
| Stream | 100 | All service waits, transfers and compute edges |
| Packed replay | 34 | All four tile epochs with local clears, excluding memory-only clocks |
| Isolated corner | 2 | Reset and two advances on the clipped tile |

All indices are zero-based. [Operand tracing](../verify/lineage.py) maps A[3,1] = −128 to lane 1 at stream clock 66. B[1,3] = 2 arrived on lane 2 at clock 21 and was reused from cache. The clean and injected streams agree on accepted traffic and boundary inputs. A separate [Python calendar](../tests/test_stream.py) matches all 159 stream clocks. Only the temporary multiplier interprets the negative A byte as 128. The previous sum was 4, so the reference gives 4 − 256 = −252 while the injected build gives 4 + 256 = 260.

The mesh replay has 61 edges, including four synthetic clears. Each edge contributes nine samples. Inactive cells are checked too. The isolated corner takes 14 edges with holds. Its shorter three-term version takes six without holds. These counts describe different stimuli and clock domains.

## Why the shortest example needs three terms

The [search](../verify/masked.py) preserves the clipped shape, original order, first failing PE, original failing depth index, operand pair and signed sum difference. It removes holds and recomputes the full drain for each candidate. Earlier terms can change the starting accumulator. The acceptance test compares every final register to the reference for the candidate's own matrices.

For this mutation each negative A contributes an extra 256 × B to its cell. The [independent check](../tests/test_masked.py) sums those errors directly, without mesh simulation. Keeping index 1 leaves eight optional indices, giving 256 ordered subsets.

| Indices | Final errors in active cells, row-major | Outcome |
|---|---|---|
| 1 | +512, +768, 0, 0 | Error remains visible |
| 1, 2 | 0, +2048, −512, +1280 | First cell alone gives a false pass |
| 1, 4, 6 | 0, 0, 0, 0 | Transient error preserved |

For indices 1, 4 and 6 the first row's B contributions sum to 2 − 1 − 1 and 3 − 1 − 2. The second A row has no negative values at those indices. Across the entire search, 48 choices restore the first cell and only 32 restore the whole tile. No one- or two-term candidate works. Exactly one of 28 three-term candidates works.

The exact search is capped at depth ten. It does not minimize arbitrary operand values, dimensions or schedules. Removing holds can lose a timing-sensitive failure. The example uses software fault injection throughout. External RTL comparison and hardware measurements remain open.
