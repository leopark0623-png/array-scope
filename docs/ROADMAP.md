# Development checkpoints

[Back to ArrayScope](../README.md)

## Verified baseline

The C++17 mesh executes fixed and arbitrary tile orders. The Python planner gives an exact small-instance reference. The offline viewer exposes 32 traces. Keep the seven-miss edge case as a regression. Run `make check` before changing the contract and again before publishing any change.

## Verified milestone — one-tile lookahead

The [memory inspector](../overlap.html) compares six pairs of bus and mesh timelines. The model now has a bounded staging buffer, one transfer port and per-transfer service intervals. The search subtracts hidden clocks and no longer skips search just because the cache fits the workload. On 5 × 7 × 10 with five slots, 28 extra bytes and 8 B/clock, row and optimal both read 105 bytes but finish in 98 and 93 clocks respectively.

Maintain both stable baselines. At 8 B/clock a 32-byte stage saves 20 of 160 clocks on the full snake example. At 2 B/clock the whole-panel rule reverses the expected effect of holds. See [experiments 03 and 04](../README.md#can-a-buffer-save-time-without-reducing-traffic). Preserve this counterexample.

## Verified milestone — resumable reads and reset

The [port replay](../handshake.html) shows a partial read, a held offer that delays a store, a split write interrupted by reset and a cancelled read. [The independent calendar](../tests/test_stream.py) checks accepted and held bytes at each clock. The slow-bus case now takes 318 clocks without holds and 326 with holds. Preserve the 13 versus 16 clock regression and both one-clock losses in [the sweep](../examples/resume.csv).

## Next experiment — first divergence and RTL

1. Define a common record for signed PE operands, valid, hold, reset and accumulator state. Derive expected products by geometric arrival, then compare an external HDL simulation with the C++ mesh clock by clock. Begin with one PE and expand to a small mesh. Record tool versions and exact commands. RTL equivalence is open.
2. Exercise first-divergence localization with intentional sign, hold and stale-state mutations. Save a compact replay containing the input, seed, controls, expected and actual samples. Keep synthetic mutations separate from simulator findings.
3. Challenge reset recovery with a different post-reset input and an explicit sink commit protocol. The current model restarts the same workload and invalidates an internal shadow matrix.
4. Include absolute ready-mask phase when studying exact scheduling with backpressure. Compare a scalable scheduler against small exact optima. Track control storage separately from payload and distinguish any synthesis estimates from device measurements.
