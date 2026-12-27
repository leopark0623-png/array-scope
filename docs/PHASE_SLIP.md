# When the evidence arrives too late

A second client shares memory with a matrix accelerator's trace reader.
The trace sink normally opens every five clocks. Suppose one gap can
last six. Can a scheduler that watches every ready edge match a scheduler
told in advance whether the gap will stretch?

**At a joint deadline of 148 clocks, the best observable policy needs
50 clocks of peer turnaround. Knowing the future would suggest 49.**
A single sample at edge 43 achieves 50. This gap is about information
available at launch, even with unlimited scheduling computation.

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)
and open [the timing experiment](../phase-slip.html). Choose **Why 49 fails**
and then **Where sampling helps**. Changing the budget retests the same
controller. Each safe-start list assumes the timing in that row is known.

## A two-row lower bound

Set arrival to 34 and initial phase to 3. At a peer budget of 49 the
final peer acceptance must occur by edge 82. The table covers all
63 candidate starts, including waits for a better port opening.

| Sink timing | Ready edges around the change | Only feasible launch | Why the other launch fails |
|---|---|---:|---|
| Fixed | 33, 38, 43, 48 | 39 | Starting at 38 can finish jointly at 149 |
| Stretched | 33, 38, 44, 49 | 38 | Starting at 39 can take 50 peer clocks |

The first distinguishing bit arrives at 43. At 38 the controller has
the same arrival and ready history in both rows. If it launches, the
fixed row can miss. If it waits, the stretched row has lost its only
safe launch. This rules out a guarantee of 49 for any policy with
these inputs. No assumption about the relative frequency of the rows
is needed.

The [replay commands](#reproduce) show separate histories that attain
the two failures. Joint and peer maxima can come from different inputs.
For a paired control, keep start 38, phase 3, resets 24 and 38, all reads
at five clocks and no holds. The extra idle clock actually **reduces**
joint time from 149 to 145. The second delivery moves from 93 to 94
but the third moves from 113 to 109. Recomputing arbitration matters.

## A controller that achieves 50

The [C++ controller](../src/phase_admission.hpp) runs from edge zero
even before the peer arrives. It launches at the first eligible edge at
or after arrival. Its free-running counter and sample survive reader resets.

- Always open at 6, 12, 18, 23, 27, 33, 39, 42, 48 and 54.
- Also open at 47 and 50 if raw trace ready was low at edge 43.

For arrival 43, stretched phase 2 requires start 48 to meet both limits.
Stretched phase 4 permits only 44 or 47. At 43 the first case is high
and the second is low, so the extra opening resolves the conflict.
A scheduler using only arrival cannot distinguish them. The
[set-intersection tests](../tests/test_phase_slip.py) also find that
43 is the only single sample time that works for all arrivals at this
budget. A sample at 47 or later already misses the earlier choice.

## What changed from fixed timing?

Use [the previous controller](PHASE_ADMISSION.md) unchanged and its
worst joint and peer figures rise from 145 and 64 to 146 and 66.
The old joint target of 145 is impossible for stretched phase 4
within the search horizon. The new controller trades joint slack for
faster peer response. Compare each column **within a row**.

| Joint limit | Arrival only | Sample 40 | Sample 43 | All prior ready bits | Future sink timing known |
|---|---:|---:|---:|---:|---:|
| 146 | 60 | 60 | 60 | 56 | 56 |
| 147 | 60 | 60 | 60 | 56 | 56 |
| 148 | 51 | 51 | 50 | 50 | 49 |
| 149 | 49 | 49 | 49 | 48 | 48 |
| 150 | 49 | 49 | 49 | 48 | 48 |

Each entry optimizes a fresh policy for its information and joint limit.
The pulse controller above implements the sample-43 entry at 148 only.
The last column knows the sink waveform, but has no knowledge of future
read delays, holds or resets.

## Clock and search contract

The [split-stall workload](SPLIT_STALL.md) has two peer slots and one
output word. The five initial phases each have two possible futures.
Fixed timing uses absolute edge modulo five. Stretched timing inserts a
low at 41 and shifts the remaining raw ready sequence right by one.
Only the sink schedule moves. Requests, memory responses, producer and
reader resets all remain on absolute time. A sample on edge t can
influence launch from t + 1. Arrival itself is visible immediately.
The controller sees neither memory state nor the peer's future readiness.

The [planner](../examples/phase_slip.py) groups timing cases with identical
observations. Launching now costs the largest peer finish in the group
and is legal only if every case meets the joint limit. Waiting one edge
splits the group by any newly observed bit. Take the largest child cost
and choose the cheaper legal action. Subtract arrival at the end. Edges
0 through 45 identify every waveform. The next unsearched open start
is 95, which already costs at least 66 clocks for arrival 54 given
minimum service of 25. All results concern peer budgets at most 65.

## Reproduce

Use C++17, Make, Python 3.10+ and Node 18+ in the extracted project.

```sh
make split-stall-check
make phase-slip-check
python3 -B examples/phase_slip.py --replay 38 3 joint
python3 -B examples/phase_slip.py --replay 39 8 peer
```

Cases 0–4 are fixed. Cases 5–9 stretch the corresponding phase.
The first target regenerates and compares the fixed search in memory.
The second checks the [stretched data](../examples/phase_slip.js) by
running the [C++ search](../tests/jitter_search.cpp) again. Use
`python3 -B examples/phase_slip.py --sweep --workers 1` for a serial sweep
after building the binaries.

For each stretched start and phase, both extrema replay through the full
split-K model with explicit ready bits and an [independent event calendar](../verify/shared_deadline.py)
that computes the next opening by date. The long-trace build accepts
256 trace-ready bits. Replays reject any run that would repeat that mask.
The ordinary binary retains its 32-bit limit. The tests compare launches
for all 550 arrival and timing pairs and check identical observed prefixes.

These are finite synthetic bounds. The stretch location is known, its
occurrence is hidden. Multiple slips, arbitrary drift, signal propagation
time and RTL equivalence remain outside the result.
