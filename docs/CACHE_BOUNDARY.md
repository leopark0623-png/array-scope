# An extra eight bytes in the same 202 clocks

[Replay three traces](../cache-boundary.html) · [One-tile timing](CADENCE.md) · [Project](../README.md)

An accelerator can return the right matrix in the expected number of clocks while wasting memory bandwidth. To reproduce that failure, the experiment discards one resident operand just after the cache reserves a pair. The temporary controller then fetches the missing bytes over its real, backpressured input path.

## Reproduce

Run from the project directory with a C++17 compiler, Python 3, Make and Node.

```sh
make cache-boundary-check
printf '2 1 2 1 2 3 4\n' | build/flight --size 1 --cache 4 --resume 1 --trace 1 --check-advance 2
```

The second command multiplies the column [1, 2] by the row [3, 4]. Visits 0 through 3 advance at clocks 2, 5, 8 and 10. Visit 2 finishes writing at clock 9. Both panels for visit 3 are resident, so there is no intervening read. The monitor reports 12 matched clocks and a null first failure. The result is [[3, 4], [6, 8]].

## Why duration can hide a lost hit

In the [default replay](../cache-boundary.html), M = 9, K = 4, N = 10, tile size = 4 and the cache holds six panels. Row order visits the clipped right edge on visit 5. Its B panel contains four rows and two columns, so reloading it transfers exactly eight bytes.

| Observation | Clean | Dropped B hit |
|---|---:|---:|
| Action at clock 152 | Advance | Read B |
| Input bytes | 76 | 84 |
| Total clocks | 202 | 202 |
| Arithmetic alarms | 0 | 0 |

The new read uses one 8-byte beat. Periodic readiness depends on absolute time. Shifting subsequent requests saves one blocked clock, cancelling the extra beat. Both runs compute the same output. Checking just the final answers and runtime would miss this extra traffic.

## Independent timing model

[AdvanceWatch](../src/advance_watch.hpp) derives tile coordinates from the visit index and the requested order. Its own table holds the latest use stamp of each panel, with A before B. It snapshots both hit decisions before updating stamps and evicts the oldest excess entries. This preserves a needed B hit when a new A enters a full cache. The implementation scans a bounded table once per tile with O(cache slots) work and storage, independent of the trace length.

Only the final accepted C byte authorizes the next visit. On the next clock the monitor expects A on an A miss, B on a B-only miss or the first advance on a double hit. A blocked beat cannot change the byte offset. Reset cancels the active visit, clears all stamps and restarts cold while the mask clocks keep running. A failure freezes the first witness.

The [Python calendar](../verify/cadence.py) builds an ordered list of recent distinct panels and calculates the expected bus payloads from the matrices, including signed products and little-endian output bytes. It checks clean traces in full and compares the first panel or action mismatch in the mutation experiment. A separate [bus oracle](../tests/test_stream.py) reconstructs the cache by scanning prior requests backwards. None of these predictors reads the controller's hit flags.

## Coverage and limits

The [experiment](../examples/cache_boundary.py) uses seed 213, two (M, K, N) shapes (5, 3, 7) and (9, 4, 10), row, column and snake orders, 2, 3 or 6 cache slots and 3- or 8-byte transfers. The mesh pauses before every fifth advance starting at the third. Read and write masks repeat 001 and 01. For each of 36 controls the experiment drops each individual hit in a separate C++ execution.

- All 210 lost hits preserved the output and escaped the arithmetic trigger. The monitor caught 82 wrong panels and 128 wrong mesh actions at the first differing clock. No control raised an alarm.
- In 157 cases the redundant read was initially blocked. In 19 cases the total runtime stayed unchanged. These subsets can overlap. The experiment checks that each unchanged runtime saved exactly as many blocked clocks as it added transfer beats.
- [Boundary tests](../tests/test_cache_boundary.py) cover 198 transitions with resets at four offsets each, for 792 runs. They also check custom permutations, clipped tiles, byte corruption, missing or reordered records and agreement with monitoring disabled.

Mode 1 retains the single-tile contract. Mode 2 supports serial visits with a shared bus and at most one absolute reset. It excludes staging, banked returns, replacement and scripted service. The C++ checker samples transfer metadata and mesh enables. It relies on the supplied job and cannot see corruption downstream of those taps. The counts describe synthetic software runs. They do not measure hardware performance, circuit area or RTL equivalence.
