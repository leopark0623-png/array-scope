# Development checkpoints

[Back to ArrayScope](../README.md)

## Verified baseline

The C++17 mesh executes fixed and arbitrary tile orders. The Python planner gives an exact small-instance reference. The offline viewer exposes 32 traces. Keep the seven-miss edge case as a regression. Run `make check` before changing the contract and again before publishing any change.

## Verified milestone — one-tile lookahead

The [memory inspector](../overlap.html) compares six pairs of bus and mesh timelines. The model now has a bounded staging buffer, one transfer port and per-transfer service intervals. The search subtracts hidden clocks and no longer skips search just because the cache fits the workload. On 5 × 7 × 10 with five slots, 28 extra bytes and 8 B/clock, row and optimal both read 105 bytes but finish in 98 and 93 clocks respectively.

Maintain both stable baselines. At 8 B/clock a 32-byte stage saves 20 of 160 clocks on the full snake example. At 2 B/clock the whole-panel rule reverses the expected effect of holds. See [experiments 03 and 04](../README.md#can-a-buffer-save-time-without-reducing-traffic). Preserve this counterexample.

## Next experiment — resumable reads under backpressure

1. Keep the serial and whole-panel policies selectable. Add a mode that may fill a panel partially without knowing future pauses. Define how a pending read yields to a store, retains its byte offset and resumes on demand. Account for metadata and payload storage separately.
2. Give the port explicit ready/valid signals. Make a blocked beat stable, including partial final beats. Test reset while data is in flight and ensure stale bytes cannot reach the next transaction.
3. Replay the slow-bus counterexample at equal storage and bandwidth. Compare all three policies against an independent byte-level reference. Check every prefix for no loss, duplication, simultaneous owners or excess occupancy. Save the smallest failing seed if a discrepancy appears.
4. Revisit exact scheduling only after the timing contract is stable. Absolute-time backpressure may invalidate a memoization key that omits the clock.

## Verification beyond the baseline

1. Define ready/valid behavior and reset semantics. Inject seeded, bounded pauses at the input and output independently. Check stable data under backpressure, no loss, no duplicates and recovery after reset.
2. Implement signed multiply-accumulate RTL, then a small mesh. Run an HDL simulator and compare valid signals and accumulator values clock by clock. Record simulator version and reproduction commands. Keep RTL results unclaimed until this succeeds.
3. Extend the inspector with synchronized traces and first-divergence navigation. Require a deliberately faulty trace to exercise mismatch reporting.
4. Compare a scalable scheduler with exact optima on small cases and fixed baselines on larger shapes. Publish adverse cases alongside improvements. Separate any future synthesis estimates from physical measurements.
