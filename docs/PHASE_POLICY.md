# Can past transfers tell us when to probe?

[Interactive comparison](../phase-drift.html#policy) · [C++ rule](../src/phase_learner.hpp) · [Sweep](../examples/phase_policy.py) · [Unconditional probes](PHASE_PROBE.md) · [ArrayScope](../README.md)

A delayed rule made better choices relative to its own baseline. **The immediate controller still finished earlier overall.** This experiment separates the value of choosing a probe from the cost of delaying evidence.

## Replay the 80-clock reversal

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), open `phase-drift.html` and select **Test the rule**. Keep **Two slow requests** and **One edge late**. Toggle **Change at 394** and **Change at 398**.

The slow phase moves from 10 to 11 modulo 64. Normal service takes 24 clocks and slow service takes 64. READY repeats 11101. At clock 394 there have been 13 grants. The newest visible transfer was issued at 345 and accepted at 369. The acceptance at 394 enables an issue, but its timing evidence enters the classifier one edge later. The controller issues at 394 in both runs.

| Change clock | Wait, last two grants | Rule, last two grants | Wait commit | Rule commit | Saved |
| ---: | --- | --- | ---: | ---: | ---: |
| 394 | 395, 459 | 394, 419 | 531 | 451 | +80 |
| 398 | 395, 419 | 394, 459 | 451 | 531 | −80 |

At 394 the new slow phase catches the waiting controller at both 395 and 459. When the change comes four clocks later, the probe hits the old slow phase at 394 and then the new one at 459. Service time is fixed at issue. A single cycle of scheduling changes which phase the next request encounters. The two histories are indistinguishable at decision time.

## What the rule can use

The [stream](../src/stream.hpp) considers only the first predicted wait after both cancellations. A refusal exhausts the decision. A probe issues the pending request in that slot. There are still 15 live requests. The underlying learner tracks three possible slow phases and restarts on contradictory transfer evidence.

The rule uses the configured evidence delay, previous grant count divided by four with integer truncation, slot reuse mode, hint offset modulo 64, whether the latest visible transfer took more than 25 clocks, and whether it arrived exactly at the evidence horizon. The horizon is the current clock or one earlier. A held reply can increase observed age. The two stored transfer records each contain a take clock and an age flag. The controller also keeps a count and a decision marker. These are software state variables. No area or clock-frequency estimate is implied.

Calibration sums the commit clocks saved by forcing the first probe versus waiting for each feature tuple. Only seven tuples have strictly positive totals. They define the [frozen table](../verify/phase_learning.py). Unseen tuples and ties wait. The rule has no input for future READY, the actual service table, first VALID, change clock or direction. The initial hint is correct in both grids.

## Timing split and results

Each row covers the same signed 3×3 job with eight READY masks, four slow delays, 64 starting phases and two slot reuse modes. Each of the 4,096 configurations has a fixed control and ten runs with an adjacent shift in either direction at one of five clocks. A shift at 9,999 emulates the fixed control, after every commit. All scenarios have equal weight.

| Grid | READY masks | Slow service | Shift clocks |
| --- | --- | --- | --- |
| Calibration | 1, 10, 1110, 011, 11101, 11110, 01111, 11111110 | 25, 32, 63, 64 | 100, 188, 203, 300, 398 |
| Held out | 0111111, 1110011, 101110111, 001101111, 11100111011, 11111111000, 1111010111101, 1011110011111 | 26, 33, 47, 62 | 119, 171, 244, 321, 411 |

Savings are sums of baseline commit index minus policy commit index over 45,056 jobs per row. Positive means earlier. Force overrides the first predicted wait whenever one exists. The rule declines some of those opportunities. Earlier and later count rule outcomes. Other jobs tie.

| Grid | Lag | Eligible | Force saved | Rule probes | Earlier | Later | Rule saved | Fixed subset saved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Calibration | 0 | 3,279 | −65,658 | 442 | 187 | 104 | 368 | −1,216 |
| Calibration | 1 | 2,097 | −31,060 | 265 | 138 | 49 | 806 | −176 |
| Held out | 0 | 1,529 | −10,864 | 455 | 193 | 145 | 762 | −884 |
| Held out | 1 | 1,386 | −6,136 | 315 | 183 | 62 | 1,774 | −674 |

**Account for the register.** On held-out timings, waiting sums to 20,532,088 at lag zero and 20,536,816 at lag one. The rule brings these to 20,531,326 and 20,535,042. Delaying evidence still costs 3,716 clocks in total. The larger within-row gain is only 0.039 clocks per job. The delayed learner also changes when a wait is predicted.

**Account for the mix.** At lag one the rule saves 2,448 clocks across 40,960 changed jobs but loses 674 across 4,096 fixed jobs. Keeping the conditional mixes unchanged, it breaks even at a changed-job fraction of 6,740 / 9,188 (about 73.4%). The grid uses 10/11. A balanced mix loses. The largest held-out gain and loss at lag one share the same READY mask 11100111011 and decision at 436. Use **Registered slot** and toggle **Keep phase fixed** to compare 42 saved with 38 lost. The rule remains opt-in.

## How much can the history reveal?

For each first wait, group the hint, reuse setting, decision clock, previous grants, visible transfers and READY prefix. Sum the gain of forcing a probe within each group and keep only positive totals. This gives an empirical upper bound for deterministic decisions using that prefix on this grid. Taking positive gains before grouping instead lets the decision see the future.

| Grid | Lag | Distinct histories | Histories with both gains and losses | Future known | Best by history |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calibration | 0 | 734 | 185 | 10,356 | 684 |
| Calibration | 1 | 535 | 103 | 8,368 | 1,514 |
| Held out | 0 | 343 | 105 | 5,228 | 2,038 |
| Held out | 1 | 314 | 95 | 4,886 | 2,072 |

Both bounds use outcomes after the fact. Neither trains on the held-out labels to make a live decision. They apply only to the first-wait choice between waiting and forcing once. Workload shape, phase period, normal latency and reset schedule remain fixed.

## Reproduce

Run from the project directory with C++17, Make, Python 3 and Node.js.

```sh
make phase-policy-check
```

The batch driver checks the signed matrix and returns grant, first VALID, acceptance, belief, conflict, probe, wait and commit clocks. Python reconstructs both alternatives independently, truncates the no-probe log to select a branch and compares the complete event record. The grid checks 540,672 timelines. The full clock-by-clock checker replays 3,780 adaptive jobs, including every issued probe. The browser model is compared with C++ for all selectable change clocks and stationary controls. The Node test uses a simulated DOM.

The flight option is `--probe-wait adaptive` with `--learn-phase accept`, `--phase-recovery restart` and the same timing constraints as the [probe fixture](PHASE_PROBE.md). In JSON, `probe_wait.decision` is the first eligible clock and `probe_wait.clock` is the actual override. A missing event is −1. This is a synthetic scheduling study. RTL timing, hardware performance and generalization to other matrix shapes remain open.
