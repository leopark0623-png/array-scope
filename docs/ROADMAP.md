# Development checkpoints

[Back to ArrayScope](../README.md)

## Verified baseline

The C++17 mesh executes fixed and arbitrary tile orders. The Python planner gives an exact small-instance reference. The offline viewer exposes 32 traces. Keep the seven-miss edge case as a regression. Run `make check` before changing the contract and again before publishing any change.

## Verified milestone — one-tile lookahead

The [memory inspector](../overlap.html) compares six pairs of bus and mesh timelines. The model now has a bounded staging buffer, one transfer port and per-transfer service intervals. The search subtracts hidden clocks and no longer skips search just because the cache fits the workload. On 5 × 7 × 10 with five slots, 28 extra bytes and 8 B/clock, row and optimal both read 105 bytes but finish in 98 and 93 clocks respectively.

Maintain both stable baselines. At 8 B/clock a 32-byte stage saves 20 of 160 clocks on the full snake example. At 2 B/clock the whole-panel rule reverses the expected effect of holds. See [experiments 03 and 04](../README.md#can-a-buffer-save-time-without-reducing-traffic). Preserve this counterexample.

## Verified milestone — resumable reads and reset

The [port replay](../handshake.html) shows a partial read, a held offer that delays a store, a split write interrupted by reset and a cancelled read. [The independent calendar](../tests/test_stream.py) checks accepted and held bytes at each clock. The slow-bus case now takes 318 clocks without holds and 326 with holds. Preserve the 13 versus 16 clock regression and both one-clock losses in [the sweep](../examples/resume.csv).

## Verified milestone — first divergence in C++

[Register captures](EDGES.md) compare the real compute mesh with a geometric prefix reference at every edge. The three temporary mutations diverge at clocks 2, 3 and 10. Every failure reproduces with the input truncated at its first mismatch. Keep the signedness example as a case that passes a final-output check. The isolated probe accepts different tiles after reset.

## Next experiment — hardware comparison and recovery

1. Use an external HDL simulator to compare one signed PE, then a small mesh, against both the C++ probe and Python reference. Preserve the [CSV contract](EDGES.md#csv-interface) and attach a witness on divergence. Record tool versions and commands. No RTL results have been obtained.
2. Extend the port model to a different workload after reset. Specify how a sink invalidates or commits previously accepted writes. The probe tests compute state only. The existing port model replays identical inputs and discards a shadow matrix.
3. Include absolute ready-mask phase when studying exact scheduling with backpressure. Compare a scalable scheduler against small exact optima. Track control storage separately from payload and distinguish synthesis estimates from measurements.
