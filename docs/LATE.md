# When old reads survive reset

A valid reply can carry the wrong product. A controller that compares only a one-bit job tag will see the same tag after two resets. A single lost ownership check can therefore produce a plausible signed result.

## Reproduce the wrong answer

Run these commands from the project directory with the [standard tools](../README.md).

```sh
make
build/late < examples/tag-wrap.txt
python3 -B tests/late_fault.py
python3 -B -m unittest discover -s tests -p test_late.py -v
python3 -B examples/late_study.py --check
node tests/late.cjs
```

The [tiny input](../examples/tag-wrap.txt) starts a 2 × 3 multiply. Consecutive resets select −1 × 7 and then 5 × 7. The middle job never issues. The last job must return **35**. All clocks are zero-based.

| Clock | Event with one tag bit | If the reuse check is removed |
|---|---|---|
| 0 | Send 2 × 3 with tag 0, due at 5 | Same |
| 1, 2 | Clear the mesh, change tag to 1 and back to 0 | Same |
| 3 | Wait because memory still owns tag 0 | Issue 5 × 7 with tag 0 |
| 5 | Discard the old reply and issue 5 × 7 | Accept 2 × 3 as the current reply and retire **6** |
| 9 | Retire **35** | Discard the real answer |

[Fault injection](../tests/late_fault.py) compiles a modified copy in a temporary directory. It checks both the incorrect result and the independent checker's first disagreement at clock 3, two edges before the wrong product. The regular executable always checks ownership.

## Explore timing and storage

Extract the ZIP and open [late.html](../late.html). Select **Extra stale reply** and inspect clock 11. Drain could not issue the middle job before its reset. Both tagged designs did, so an obsolete packet consumes the only ready slot and pushes the result from 11 to 15. Switch to **Earlier result** for the opposite outcome, from 14 to 6. Under **Late cleanup**, two bits give a result at 7 while stale replies occupy the link until 15.

This separate [sweep](../examples/late.csv) resets at 1 and 3, with a fixed two-clock delay for the final job. The first two delays each range from 1 through 8. Each pair uses all 15 nonzero four-bit ready masks. Every policy returns 35. Counts compare the result clock against drain on the same 960 synthetic inputs.

| Policy | Earlier | Same | Later | Reserved packets | Peak observed |
|---|---:|---:|---:|---:|---:|
| Drain | 0 | 960 | 0 | 1 | 1 |
| 1 bit | 96 | 542 | 322 | 2 | 2 |
| 2 bits | 429 | 375 | 156 | 4 | 3 |

With b tag bits, a fully provisioned return store reserves 2^b packets, each with up to 2D bytes of operands and b tag bits. At D = 8 the three payload budgets are 16, 32 and 64 bytes. Tag storage adds 0, 2 or 8 bits if tags are explicit. This estimate excludes valid bits, ordering metadata, control, routing, memory and the mesh. These are model budgets and simulated clocks. No physical timing, area or power is inferred.

## Multiple reads per job

The optional [bounded window](REORDER.md) supports one to four reservations, per-diagonal delays and independent mesh enables. The interface below describes the default mode.

## Interface and ordering

[The C++ probe](../src/late.cpp) uses the production mesh on one preloaded tile. Supply whitespace-separated input.

- Header `D H K W b N ready`. Array size D is 1–16. H and W are 1–D, K is 1–128, b is 0–2, N is 1–64. The binary ready string has 1–64 characters including a one. Repeat from the left starting at clock 0.
- Each job supplies `reset delay`, then row-major signed INT8 matrices H × K and K × W. Delay is 1–64 clocks per request. Use −1 for the initial job. Later resets are strictly increasing absolute clocks starting at zero or later. They must interrupt the current job by its retirement edge. The capture limit is 200,000 cell-clock samples including idle edges. Invalid input exits with status 2.
- Reset wins over service and issue. It advances the job, clears the mesh and leaves all outstanding replies intact. The next edge can issue again. There is at most one live packet per tag. Tag equals job number modulo 2^b. With zero bits every job uses the same slot.
- A request packs one diagonal of inputs. A reply becomes eligible at issue plus delay. Earliest due wins, then oldest issue. A blocked reply stays at the head through resets. On a ready edge consume at most one reply, taking a matching awaited packet or discarding a stale one. Check tag availability **after** consumption so a freed slot can be reused immediately.
- A take advances the mesh once. After K + max(H,W) − 1 input diagonals, the remaining min(H,W) − 1 steps advance without new input. A stale drop can coincide with one of these steps.

JSON trace rows give the active job (`epoch`), issued diagonal (`issue`), offered request clock (`offer`) and offered `tag` with −1 for missing fields. They also report the link action, mesh advance, reuse guard, post-edge packet count and row-major cell states in [edge format](EDGES.md). Summary fields give the product `c`, retirement clock `finish`, last captured clock `quiet` when retired and drained, peak occupancy, guard waits and dropped replies.

[Python](../verify/late.py) tracks full job identities independently of the finite hardware tags, reconstructs cells from geometric prefix sums and computes a direct final product. [The viewer test](../tests/late.cjs) compares return decisions against C++ across 31,779 clocks. The viewer covers the single-cell sweep. [Additional tests](../tests/test_late.py) cover rectangular tiles, repeated resets, held replies, signed limits and malformed inputs.

The [multi-tile bank model](BANK_RESET.md) still clears its local response register on reset. The default probe assumes a single clock, one active request at a time and a fixed latency per job. It does not simulate a shared multi-tile return bus, asynchronous crossings or RTL.
