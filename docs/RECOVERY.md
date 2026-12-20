# Atomic output and reset

[ArrayScope](../README.md) · [Sweep viewer](../recovery.html) · [CSV](../examples/recovery.csv) · [Sink](../src/sink.hpp) · [Producer](../src/stream.hpp)

A port handshake acknowledges a beat. A consumer that needs a complete matrix must also know which beats belong together and whether their job survived. ArrayScope models that distinction with a private output bank and a separate commit handshake.

## Run the race

```sh
make
./build/arrayscope --resume 1 --replace 1 --reset-at 99 --commit-ready 00001 \
  --read-ready 10000 --write-ready 001 --size 2 --order snake --bandwidth 3 \
  --stage 10 --stalls 1 --trace 1 < examples/replacement.txt
```

The [synthetic input](../examples/replacement.txt) contains two complete matrix problems, one after the other, in the [original format](MODEL.md#input-and-output). Job A multiplies 2 × 5 by 5 × 4, job B multiplies 3 × 2 by 2 × 1. The first produces eight words and the second three. Job letters refer to entire multiplications here. Both use the same mesh and masks. Both inputs must be valid even if the first job completes before reset. Use a fixed row, col or snake order because the two tile grids may differ.

Before interruption, the final store would transfer at clock 95. The commit mask accepts only at absolute clocks congruent to 4 modulo 5. The next opportunity is 99. Change just the reset clock to obtain these results.

| Reset clock | Interrupted action | Bytes discarded | Total accepted output bytes | First visible output | Commit clock |
| ---: | --- | ---: | ---: | --- | ---: |
| 95 | Last byte | 31 | 43 | B | 129 |
| 96 | Blocked commit | 32 | 44 | B | 129 |
| 99 | Ready commit | 32 | 44 | B | 129 |
| 100 | Already finished | 0 | 32 | A | 99 |

At 99, reset wins even though commit is ready. The next edge begins a cold run of B, whose output is [9217, −11851, 10537] as a column. No byte of A becomes visible. At 100 the run has already ended. B never starts. A commit cannot be revoked by a later reset.

## Protocol

1. A fresh generation reserves one pending bank. A validated tile route covers each output word exactly once. Ordered, accepted C beats must match the active generation, tile and next byte offset. The sink scatters tile bytes into row-major matrix addresses and supports split little-endian words.
2. A full bank enables a zero-payload K offer on the following clock. The producer holds it until accepted or reset. On acceptance the bank becomes visible as a unit. Publication swaps ownership of the bank. No separate copy delay is charged. In ordinary resume mode the same sink publishes implicitly after the last accepted write, preserving baseline timings.
3. Reset discards all pending bytes, even if all words have arrived. It consumes one clock, cancels any offer, invalidates the cache and staging state and restarts at tile zero with the second problem. Ready masks continue in absolute time. The CLI accepts one reset and ends at the first successful publication. The sink itself retains a previously published bank across failed transactions. Generation identifiers increase strictly and cannot be reused.
4. A duplicate, stale, out-of-order, oversized or malformed beat and a premature commit raise protocol errors. The model assumes an ordered, synchronous channel with no outstanding response queue. It does not provide a retry policy for transport faults.

**Trace fields.** In replacement mode, dimensions and origins describe the winning job. The input supplies the other shape. Each frame carries the active generation (the cancelled one on reset), pending byte count and visible generation after the edge. Value −1 means no publication. A commit frame has phase `commit`, panel `K`, no tile and empty data. Blocked commits count toward `stats.blocked`. The transaction summary satisfies `write_bytes = discarded_bytes + committed_bytes`. The commit clock is zero-based. Recovery time counts clocks from the first edge after reset through acceptance, inclusive.

**Costs.** Publication requires a pending bank of 4MN bytes for one M × N output. Keeping an older output visible concurrently adds its own payload. Two equal maximum-size banks total 128 KiB. In this CLI example only one bank contains a result at a time. The 10-byte prefetch stage is separate. Route validation, a coverage bitmap, C++ allocations and return-value decoding are host operations outside simulated timing. With the fixture's masks a commit adds one to five clocks depending on phase. The 100 active reset positions give B a 30–39 clock recovery window. The observed range includes reads, compute, writes and commit. These are simulated latencies under specified masks.

## Evidence

[Independent checks](../tests/test_replace.py) splice two calendars at the reset boundary, rotating read and write masks by elapsed time. They derive commit time separately and compare every byte, occupancy, visibility transition, final shape and result across 101 sweep rows and 80 seeded shape pairs. The [consumer test](../tests/sink.cpp) first publishes a sentinel, aborts every prefix of an eight-byte bank, then tries stale and malformed requests before committing a reversed tile order. [Viewer checks](../tests/recovery.cjs) compare every slider position to the CSV. Run `make check` to rebuild the evidence in memory. The model does not establish RTL equivalence, cache coherency, power-loss durability or atomicity on a physical bus.
