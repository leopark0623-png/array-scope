# When should the scheduler listen?

[Offline timing lab](../pause-revision.html) · [Controller](../src/pause_revision.hpp) · [Compiler](../examples/pause_revision.cpp) · [Independent search](../tests/test_pause_revision.py) · [Original ambiguity](CALENDAR_SWITCH.md)

A controller sees two identical job durations, 932 and 924 clocks, before memory timing can change. It can reserve an early pause and revise the rest after one more reading. **Which job should it observe?**

For the calibrated launch below, the best single plan has a worst excess of 744 clocks. Observing job 15 after pausing once reduces this to 546. That is a **26.6% reduction in worst excess**. The batch still takes tens of thousands of clocks. A one-clock launch shift breaks the result.

## Reproduce

Use a C++17 compiler, Make, Python 3.10+ with its standard library and Node.js 18+. From the project directory run

```sh
make pause-revision-check
python3 -B examples/pause_revision.py --sample 15 --cut 35 --error 2
python3 -B examples/pause_revision.py --cut 7 --error 1
python3 -B examples/pause_revision.py --cut 7 --error 2
```

The target builds the controller tests and offline compiler, checks selected paths job by job with the C++ flight simulator, regenerates the policies in memory and checks the embedded HTML data. Use `--emit` to export JSON. To verify the underlying duration tables as well, run `make phase-gaps-check pause-transfer-check calendar-switch-check`. Extract the project ZIP and open the HTML locally. The page uses precomputed policies and replays the jobs in JavaScript without a server.

## Experiment

- Start at absolute phase 2,016 of a 2,112-clock period with delayed setup. The first job lasts 932 clocks. Setup applies once. All 64 jobs execute serially. Memory stays stationary through job *c* and uses the moving calendar afterward. Enumerate *c* from 2 through 64, including no change. See [calendar definitions](CALENDAR_SWITCH.md).
- Spend exactly three two-clock gaps after distinct jobs from 3 through 63. The reference knows *c* and chooses the fastest of all 35,990 triples under this same budget. Excess means elapsed clocks minus that reference for that cut. The reference remains fixed while we change the controller's constraints.
- Choose a sample job *m* in advance. The only live input is its duration plus an integer error from −2 to +2, divided into 16-clock bins by rounding down. Noise affects the reading only. The controller has no phase, cut or calendar input.
- The decision after job *m* is already locked. Job *m+1* supplies a lookup window. The earliest change is the gap after *m+1*. Locking through a later job *k* moves the first mutable boundary to *k+1*. This charges an opportunity cost in jobs. No processor latency or lookup clock frequency is assumed.

| Decision rule | Sample | Locked through | Worst excess, clocks |
|---|---:|---:|---:|
| Best single plan, gaps 26, 41, 44 | none | all | 744 |
| Revise after the earliest reading | 3 | 3 | 626 |
| Wait, spend nothing through the reading | 15 | 15 | 594 |
| Best wait across jobs 3–60 | 12 (first tie) | 12 | 552 |
| **Pause after job 5, then revise** | **15** | **15** | **546** |
| Allow five more locked jobs | 15 | 20 | 546 |
| Allow six more locked jobs | 15 | 21 | 562 |
| Lock every gap | 15 | 63 | 744 |

At job 15, reserving the first gap saves 48 clocks of worst excess against waiting. If both rules can choose the observation time, the advantage shrinks to six. The lab compares each revised policy with the best single plan under its spending rule. In wait mode the single plan must also wait. The reference in the denominator always permits gaps from job 3.

## Why the compiler is exact for this policy class

Group triples by the **entire** sequence of gaps through *k*, including decisions to leave a boundary empty. Within one group each cut produces the same observed duration for every suffix. For each bin, collect all cuts that can produce it under any allowed error. Select the triple in this group with the smallest maximum excess over those cuts. Each bin can choose independently because all branches share the prefix. Take the maximum over bins, then the minimum over prefix groups. The first lexicographic minimizer breaks ties. The offline score matrix has 2,267,370 integer entries for the 63 cuts. The live controller stores a fallback and sparse bin choices. It never searches the matrix.

| Reported clocks | Gap jobs for the job 15 policy |
|---|---|
| 880–895 | 5, 22, 31 |
| 912–927 | 5, 31, 41 |
| 928–943 | 5, 18, 29 |
| 944–959 | 5, 16, 22 |
| 960–975 | 5, 20, 43 |
| No report or unseen valid bin | 5, 40, 47 |

The fallback minimizes worst excess conditional on that prefix. Missing data is outside the ±2 guarantee. A missing report at cut 11 costs 884 extra clocks. The controller rejects conflicting prefixes, mistimed reports and out-of-range values before advancing state.

## Cases worth replaying

1. **The pair can mislead.** Restricting the experiment to cuts 2 and 64 reproduces the original 150-clock compromise. Forbidding the job 3 gap raises the best single-plan peak to 182. Reading job 3 then separates 924 and 884 even with ±2 error, cutting the peak to 44. With all 63 cuts the job 3 result is 626.
2. **A bin boundary matters.** Click **943 → 944** twice. At cut 7 the same job takes 942 clocks. Changing the error from +1 to +2 moves the two remaining pauses and changes elapsed time from 57,500 to 57,632. The first pause stays at job 5.
3. **Worst-case optimization can lose on an individual batch.** At cut 35 and error +2, the revised plan takes 58,312 clocks versus 58,268 for the single plan. The reference is 57,766. The revised plan loses by 44 even as it achieves a lower peak across cuts.
4. **Start one clock early.** Reuse the job 15 policy at phase 2,015 and cut 15 with zero error. The report is 924. The plan takes 58,953 clocks against a newly enumerated optimum of 57,501. Its 1,452-clock excess exceeds the single plan's 818. The test replays all three paths directly. This out-of-calibration case is separate from the plotted sweep.

Python independently enumerates elapsed costs with cached uninterrupted segments. It binary-searches an acceptable loss using bit masks of failing cuts and all five errors for selected deadlines. C++ replays every generated policy at every allowed cut and error. Node exercises the HTML controls and checks 52,920 combinations across 61 revision, 58 wait and 49 delay settings. Some settings deliberately overlap. The checks share the underlying synthetic timing data. They do not establish browser rendering, hardware cost, RTL equivalence, performance under repeated changes or robustness to unknown phase.
