# Did each byte reach the requested address?

Two output words can have identical values. Exchanging their destinations leaves the product unchanged. An address observation at the write boundary can reveal a routing fault that no comparison of those two values can see.

![Comparison counts and detection coverage on an eight-byte port](../examples/address_watch.svg)

## Try the counterexample

Extract the ZIP with its examples directory intact and open [Write destinations](../tile-origin.html#addressWatch) locally. Select **Two equal words** and the **8 B** port. The outer product of [1, 2, −1, 1] and [4, 5, 6, 7] places 5 at both C[0,1] and C[3,1]. The two words start at byte addresses 4 and 52.

- **Redirect writes** exchanges the two destinations byte by byte. At clock 8, address 4 lands at 52. The beat starts at 0, so checking only that start misses the error. The full monitor flags eight writes. The word-start monitor flags two.
- **Swap after writing** exchanges the same two complete words just before commit. All addresses were correct when observed. The published values also match the product. The fault is invisible to both checks.
- **Two unequal words** changes the second experiment. The snapshot now reveals a change despite a clean write-address report.

Select any two grid cells to replay another pair. The page reads saved C++ results. It needs no server or hardware.

## Run from source

Use Make, a C++17 compiler, Python 3 and Node.js from the project folder.

```sh
make port-capture-check
make build/sink-test && ./build/sink-test
echo '4 1 4  1 2 -1 1  4 5 6 7' | build/arrayscope \
  --resume 1 --size 2 --order snake --bandwidth 8 --stalls 1 \
  --write-ready 001 --watch-address 3 --check-store 2 --snapshot-extra 0
```

The clean run takes 39 model clocks. It records 64 writes, 16 comparisons and zero mismatches with the clock trace off. The [example generator](../examples/address_watch.py) compiles a temporary sink variant. Run `python3 -B examples/address_watch.py` to check the saved cases against new runs. Injection is confined to the temporary build.

## How the cursor works

[OutputSink](../src/sink.hpp) observes the byte location selected for the assignment, relative to the beginning of the pending bank. [AddressWatch](../src/address_watch.hpp) independently walks rows, columns and byte lanes using the requested traversal and job dimensions. It clips partial tiles and reverses tile columns on odd snake rows. The cursor uses neither the bank's tile descriptors nor its address calculation. It advances only when a byte is written. Held offers have no effect.

With `--resume 1`, choose `--watch-address 1` for every byte, `2` for the first byte of each accepted transfer or `3` for the first byte of each INT32 word. Zero or omission disables the observer. Modes 4–6 [rotate one check per accepted transfer](LANE_ROTATION.md). Mode 7 [shares a single phase across spans](SHARED_PHASE.md). All modes advance over every write. The sampling policy determines when the expected and actual addresses are compared.

The JSON field `address_watch` counts byte writes, comparisons and sampled mismatches across attempts. `first` preserves the first sampled failure even after cancellation. `final_job_first` resets on each new attempt. Each witness records the zero-based clock, generation, tile ordinal, tile-local offset, stream position and expected and observed bank byte addresses. An empty witness means no sampled mismatch. Use the [snapshot check](SNAPSHOT_CHECK.md) separately to compare accepted and visible data.

## Comparison cost versus coverage

Each trial redirects one unordered pair of whole INT32 destinations, preserving lane order. The 4 × 4 output uses four 2 × 2 tiles in snake order. Read each policy column as comparisons per run → detected pairs out of 120.

| Port | Model clocks | Every byte | Beat start | Word start |
|---|---:|---:|---:|---:|
| 3 B | 87 | 64 → 120 | 24 → 120 | 16 → 120 |
| 8 B | 39 | 64 → 120 | 8 → 92 | 16 → 120 |
| 16 B | 27 | 64 → 120 | 4 → 54 | 16 → 120 |

For an 8 B transfer each beat starts on the first of two words. Eight words have no sampled byte. Choosing two of those eight gives 28 missed pairs. At 16 B the first byte of each tile is sampled, leaving 12 unsampled words and 66 missed pairs. At 3 B each four-byte word contains at least one beat start.

Word starts save 48 of 64 address comparisons while detecting every whole-word redirection, including four equal-value pairs. That result depends on the fault model. When any two individual byte destinations can trade places, the 8 B experiment gives a different result.

| Policy | Sampled bytes | Missed byte pairs | Detected byte pairs |
|---|---:|---:|---:|
| Every byte | 64 | 0 | 2,016 |
| Beat start | 8 | 1,540 | 476 |
| Word start | 16 | 1,128 | 888 |

A swap escapes when both endpoints are outside the sample. For example, word starts leave 48 bytes unchecked, so 48 × 47 ÷ 2 = 1,128 pairs escape. These counts cover deterministic swaps under the stated geometry. They do not estimate field failure rates.

The cursor, counters and two witnesses use fixed space. On an x86-64 build with GCC 14.2, `sizeof(arrayscope::AddressWatch)` was 192 bytes with shared phase support, including the configuration reference and padding. This excludes shared job configuration, any separately enabled trace, and serialization. Only mode 6 allocates additional map entries for distinct spans longer than one byte. Their storage is outside the object size. Counts describe comparator work only. The observer adds no simulated clocks. CPU time, gate area and hardware timing have not been measured.

## Independent evidence and limits

[Python tests](../tests/test_address_watch.py) flatten logical coordinates and combine them with a separate service calendar. They compare the first mismatch clock, position and address against the saved sweep and check visibility on late swaps. The [batch driver](../tests/address_domain.cpp) runs the C++ stream with all 2,016 byte pairs through all three policies. Python checks the resulting signed words byte for byte and verifies all 6,048 reports.

Further tests cover irregular tile boundaries, custom and column order, backpressure, the last byte of a 65,536-byte bank, reset on every edge of a replacement experiment, and retained output with an aborted six-byte update. The retained case cross-checks the compact report against all 134 recorded writes.

The monitor trusts the configuration and that every bank write invokes the observation hook. It does not establish liveness, detect a missing final write on its own, or see silent corruption downstream. A correct address can carry an incorrect value. These are software experiments with synthetic operands.
