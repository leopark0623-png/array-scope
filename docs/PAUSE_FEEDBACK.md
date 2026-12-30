# A two-clock error changes the schedule

[Open the feedback panel](../phase-gaps.html#feedback) · [Runtime controller](../src/pause_feedback.hpp) · [Offline compiler](../examples/compile_feedback.cpp) · [Replay](../examples/pause_feedback.py)

A controller gets one observation before placing three two-clock pauses in a 64-job batch. It can see how long the first job took, rounded down to a bin of eight clocks. Can that information beat a fixed plan if the reading is slightly wrong?

**Only by a small margin in this model.** The tolerant table reduces the worst excess over the offline optimum from 1,248 to 1,234 clocks. A table designed for perfect readings can reach 1,512 with a two-clock error. For individual batches the fixed plan can still win.

## Reproduce the boundary

Use Make, C++17, Python 3.10+ and Node.js 18+ from the project directory.

```sh
make pause-feedback-check
python3 -B examples/pause_feedback.py --start 1262 --error 2
python3 -B examples/pause_feedback.py --start 1450 --warm --error 0
```

The first command builds the controller and compiler, verifies the observation bins, checks the lower bound, replays selected C++ flights and runs the panel tests. Use `make phase-gaps-check` to audit the underlying table. The [finite schedule experiment](FINITE_SCHEDULE.md) describes the timing model and the original fixed plan.

Open `phase-gaps.html` locally and select **Test feedback**, then **Cross a bin**. At phase 1,262 under delayed setup, job one takes 894 clocks. A +1 reading stays in bin 111. A +2 reading moves to bin 112. Only the reported value changes. The shift does not add two idle clocks.

| Schedule at reading 896 | Pause after jobs | Elapsed clocks | Extra clocks |
|---|---|---:|---:|
| Knows the phase and setup | 4, 22, 32 | 57,330 | 0 |
| Fixed | 17, 32, 51 | 58,578 | 1,248 |
| Assumes exact sensing | 21, 26, 41 | 58,842 | 1,512 |
| Tolerates ±2 | 16, 31, 50 | 58,478 | 1,148 |

At +1 both feedback tables choose 19, 34 and 53, finishing 720 clocks above the optimum. **Fixed wins** shows a different failure at warm phase 1,450. With no reading error the tolerant plan loses 996 clocks to the fixed plan.

## What the controller knows

The synthetic workload uses the [moving service model](PHASE_CHAIN.md). Both policies use progress retries. Delayed setup costs eight clocks on job one. The first job receives no scheduling instructions. The runtime receives only its reported duration and a configuration selecting one of two tables. It divides the count by eight, selects three job numbers and then advances only on commits. Two runs with the same bin and configuration therefore receive identical actions at every job number. Phase, setup, later timestamps and future memory responses never enter the lookup.

Job two provides a decision window. The first eligible pause follows job two, and the last follows job 63. Each selected boundary adds exactly two clocks. The reference optimum can pause after job one. The model assumes lookup completes before the second commit. The replay process precomputes the resulting action mask from the first observation and uses it to drive fresh C++ jobs.

The exact table stores 12 triples and the tolerant table 13. Each triple uses three bytes, so the tolerant payload is 39 bytes. Both tables together with a three-byte fallback occupy 78 bytes of logical table data. Each active batch stores one triple and a one-byte counter. These counts exclude instructions, the duration sensor and any physical implementation costs. Readings outside the stored bins use the fixed plan. Values outside 1 through 65,535 are rejected.

## How to select the table

For each of 2,112 phases and two setup choices, subtract the minimum legal completion time from the schedule's completion time. Call this difference regret. The [compiler](../examples/compile_feedback.cpp) computes that minimum over all 39,711 triples. It then searches 37,820 triples per bin with the first pause at job two or later.

1. Assign each scenario to every bin reachable under the allowed integer sensor error. Collapse equivalent first free phases within a bin. The common first job cost cancels in regret.
2. Find the minimum achievable worst regret in each bin. Their maximum is a global cap because bin decisions are independent.
3. Within each bin, choose the smallest **nominal** total regret under that cap. Count each original scenario at its clean reading. Scenarios reachable only via error constrain the cap with zero nominal weight. Break ties by earliest tuple.

The compiler precomputes gapless run durations for four segments per candidate. The offline search and its tables are separate from the runtime controller.

## Independent checks and limits

| Policy | Clean mean regret | Worst clean | Worst with integer errors from −2 to +2 |
|---|---:|---:|---:|
| Fixed | 817.71 | 1,248 | 1,248 |
| Exact sensor | 816.12 | 1,234 | 1,512 |
| Tolerant | 817.16 | 1,234 | 1,234 |

The [tests](../tests/test_pause_feedback.py) check 21,120 combinations per table, comparing runtime choices, compiler output and job-by-job costs. A reverse Python recurrence checks the ideal cost against the earlier C++ oracle. For clean readings the tolerant plan improves 1,846 scenarios, loses 1,702 and ties 676 against fixed. Means weight every scenario equally.

**Why 1,234 is tight.** Even with zero error, readings 880 through 887 all produce bin 110. That bin contains 324 distinct first free phases. An independent Python search steps each of the 37,820 eligible triples until it finds a member with regret at least 1,234. Every triple has such a witness. The tolerant controller attains that bound across the entire specified error set. This proof applies only to the stated observation and action space.

The search and evaluation share a deterministic synthetic calendar. They establish an exhaustive in-model result. Other workloads, repeated observations, variable lookup delays and overlapping jobs remain open. The controller is C++ software. No RTL simulation, synthesis or hardware measurement is claimed.
