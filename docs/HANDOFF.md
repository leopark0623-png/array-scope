# When a faster run publishes a different matrix

[ArrayScope](../README.md) · [Open the inspector](../return-lane.html#handoff) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

At reset clock 152, one scheduler finishes at clock 151 and the other at 207. **Those 56 clocks do not measure a speedup.** The first scheduler publishes three words from job 1. The second discards those words and publishes four from job 2.

![Overlap and drain publish different jobs for eight reset positions](../examples/handoff.svg)

Extract the ZIP and open `return-lane.html`. Under **Did the two runs finish the same job?**, try **Tie at 151**, **One clock later** and **After both**. Each column is a separate experiment with the second reset at the indicated clock. Colors encode the winning job. The table shows accepted publication time, bytes discarded on reset and the number of stalled job 1 publication offers.

## What changes at the boundary?

The synthetic input contains three signed INT8 multiplications. A reset at clock 65 cancels job 0 after a blocking read. Job 1 computes a 1 × 3 matrix. A second reset selects job 2, which computes a 2 × 2 matrix. A run ends at the first accepted publication. A later reset in the plan cannot retract a committed result.

**Drain** waits for cancelled spill requests before starting the next job. **Overlap** allows the new computation to start earlier while maintaining the store fence. Both policies first flush cancelled panel responses. Both use a single shared round-robin response lane, ten spill slots, six panel slots and a 140-byte scratch budget. The receiver accepts a result only on clocks congruent to 7 modulo 8. A reset has priority over acceptance.

| Second reset | Overlap · job @ clock | Drain · job @ clock | Interpretation |
|---:|---:|---:|---|
| 151 | 2 @ 199 | 2 @ 207 | Both discard 12 bytes. Overlap saves 8 clocks. |
| 152 | 1 @ 151 | 2 @ 207 | Only drain encounters the second reset. |
| 159 | 1 @ 151 | 2 @ 215 | Drain loses its first ready edge to reset. |
| 160 | 1 @ 151 | 1 @ 159 | Both publish job 1. Overlap saves 8 clocks. |

The [generator](../examples/handoff.py) compares every event with the Python timing reference for each policy and each second reset from 66 through 160. **Eight of 95 positions** (152–159) produce different winners. For a valid latency comparison, first match the job ID and verify the delivered matrix. An application that needs the newest request even after an earlier commit would need a different interface.

## Diagnose a capture

Run these commands from the project root. The checked-in [plan](../examples/handoff-plan.json) supplies the original matrices, pass depths, reset clocks, receiver mask, restart mode and memory configuration separately from the trace. It uses overlap and resets at 65 and 151.

```sh
python3 -B -m verify.diagnose examples/handoff-control.json --slots 10 --plan examples/handoff-plan.json --signals both
python3 -B -m verify.diagnose examples/handoff-reset.json --slots 10 --plan examples/handoff-plan.json --signals reset --persistent
python3 -B -m verify.diagnose examples/handoff-prefix.json --slots 10 --plan examples/handoff-plan.json
```

The third command **should exit with an error**. Both injected faults pass the output-only consumer check, including the correct job ID, matrix and acceptance clock. The [plan audit](../verify/handoff.py) and [guard checker](../verify/diagnose.py) use different evidence.

- [Control](../examples/handoff-control.json) checks 5, 6 and 6 pair merges in successive jobs. The cancelled read returns at 99 while job 1 writes a clipped word. Job 1 stages 12 bytes and waits six clocks. Reset wins at 151. The final result is `[-15, 7, 43, -28]` at 199.
- [Missing wait clears](../examples/handoff-reset.json) leaves the wait bit set at both resets. All non-probe fields match the control. A single missed clear cannot explain the two readings. Adding `--persistent` tests a controller that skips every reset clear. This is the only matching hypothesis in this experiment. With just one reset it can be indistinguishable from a transient fault.
- [Corrupt partial sum](../examples/handoff-prefix.json) increments the first accumulator before its first merge. The arithmetic checker reports `clock 31 job 0 M expected [-36, -47], got [-35, -47]`. Reset later cancels that job. Looking only at the surviving output would hide this error.

The checker builds a per-job sequence of partial sums from the input matrices using Python integers. It verifies the order, address, width and values of merges, spill writes and staged outputs, including offers under backpressure. It tracks panel and spill ownership separately. In the drain case with a second reset at 111, three clocks of cancelled panel service precede the spill drain. A test rejects a new panel issue during that interval. The consumer requires one complete, accepted publication with the expected owner, width, ready phase and byte accounting.

## Reproduce and extend

```sh
make handoff-check
make handoff-sweep
```

The first target needs Python 3, Node.js, Make and a C++17 compiler. It compiles the two faulty variants in temporary directories, checks JSON fixtures, runs [negative and boundary tests](../tests/test_handoff.py) and tests the offline controls. The sweep also runs 512 schedules per delay convention with seed 109.

| Delay assignment | Clocks | Job switches | Cancelled spill replies |
|---|---:|---:|---:|
| By issued transaction | 280,148 | 1,936 | 138 |
| By logical operation | 280,180 | 1,936 | 131 |

For a new direct-setup `guarded` run, call `verify.handoff.make_plan(args, opts)` before `verify.split_k.run(*args, **opts, observe=True)` as in the generator. Save each object as JSON. Supply the configured spill slot count separately. The CLI requires a plan for replacement captures. It checks logical work and publication on the observed schedule. Exact panel timing and arbitration are checked separately during generated regressions. The [descriptor extension](SHADOW.md) adds fetch and shadow write checks. Arbitrary combinations of faults, RTL simulation, hardware measurements and synthesis are outside this experiment.
