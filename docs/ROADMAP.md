# Development checkpoints

[Back to ArrayScope](../README.md)

## Verified baseline

The C++17 mesh executes fixed and arbitrary tile orders. The Python planner gives an exact small-instance reference. The offline viewer exposes 32 traces. Keep the seven-miss edge case as a regression. Run `make check` before changing the contract and again before publishing any change.

## Next experiment — memory overlap

Model a finite input staging buffer and a shared transfer port. Keep the existing serialized engine as the default reference. Specify when a staged panel becomes visible, how many bytes the buffer holds, which transfers can block and when a panel may be evicted.

- Compare a one-tile case, a steady stream and a clipped last tile. Include a case in which prefetch has no benefit.
- Log transfer requests and completions. Check that the bus never serves two owners on one clock, that buffer occupancy stays within its bound and that a consumer never reads a partial panel.
- Cross-check the event log with a separate service-time model. Match the existing matrix oracle for every schedule. Preserve the first failing seed and its smallest reproducible input.
- Compare the original schedule and the new one at the same bandwidth and operand capacity. Report saved cycles and any extra storage separately. Reassess whether the current planner's cost function still applies.

## Verification beyond the baseline

1. Define ready/valid behavior and reset semantics. Inject seeded, bounded pauses at the input and output independently. Check stable data under backpressure, no loss, no duplicates and recovery after reset.
2. Implement signed multiply-accumulate RTL, then a small mesh. Run an HDL simulator and compare valid signals and accumulator values clock by clock. Record simulator version and reproduction commands. Keep RTL results unclaimed until this succeeds.
3. Extend the inspector with synchronized traces and first-divergence navigation. Require a deliberately faulty trace to exercise mismatch reporting.
4. Compare a scalable scheduler with exact optima on small cases and fixed baselines on larger shapes. Publish adverse cases alongside improvements. Separate any future synthesis estimates from physical measurements.
