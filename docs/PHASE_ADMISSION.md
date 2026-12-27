# One sample closes a deadline gap

An eight-read burst shares a memory port with the matrix trace reader.
Both clients must finish by clock **145**, and the peer gets **65 clocks**
from arrival to its final acceptance. With two read slots and a one-word
output register, an arrival-only scheduler needs 66 clocks in the worst
case. Sampling trace ready once brings that bound to **64**, matching a
scheduler that knows the trace phase from the beginning.

[Open the offline experiment](../phase-admission.html) after extracting the
[ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Keep arrival 40 and switch between phases 1 and 0. The two limits constrain
different decisions.

## A decision with no safe default

At arrival 40 the peer must finish by 105. Each pair below gives the
worst joint finish and the worst peer turnaround, in clocks. They can
come from different histories.

| Start | Phase 0 | Phase 1 | Phase 2 | Phase 3 | Phase 4 |
|---|---|---|---|---|---|
| 41 | **146** / 44 | 142 / 44 | 143 / 46 | 144 / 46 | 145 / 44 |
| 60 | 141 / 64 | 142 / **66** | 143 / **66** | 144 / 62 | 145 / 62 |

Among **all** candidate starts, phase 0 only permits 60 at these limits.
Phase 1 excludes 60. Their intersection is empty. Raising the peer budget
to 66 makes an arrival-only policy feasible. Lowering it to 63 leaves
phase 0 with no choice even with perfect phase information.

The [C++ controller](../src/phase_admission.hpp) normally launches at the
first of edges 14, 24, 39 and 60 at or after arrival. It adds just one
opportunity at 41 if trace ready was low at 40. This changes eight of 275
arrival and phase pairs, all at arrivals 40 and 41. For arrival 40 and
phase 1, the worst peer turnaround drops from 66 to 44. Across the whole
workload the limiting case moves to phase 0, where it takes 64.

## What the controller can observe

The controller starts at edge zero, receives one arrival pulse on edges
0–54 and can launch on the arrival edge. The trace sink presents a raw
ready input exactly when the absolute edge modulo five equals its fixed
phase. It keeps running through reader resets, including when no word is
valid. A high sample at edge 40 identifies phase 0. A low sample leaves
phases 1–4 indistinguishable. The sample is stored even if arrival is at
41. No choice through edge 40 uses it. Only the arrival history, this
one bit and the common clock affect launch.

The controller cannot see future peer stalls, read delays or resets. The
peer ready input is separate from the trace ready signal. Sampling a
successful transfer instead of raw ready, starting the counter at arrival,
or restarting it on reader reset would invalidate this argument. The
controller selects the start for the existing reader model. Its cost
includes a retained sample and a launch condition. No gate count or
timing result has been measured.

### What if the observed wire is delayed?

Keep the reader phase fixed and delay only the controller's copy of ready.
One extra clock on that path raises the worst joint finish to 146 while
peer turnaround stays at 64. Three clocks give maxima of 146 and 66.
Five clocks restore the original bounds because the input repeats every
five edges. This fault injection assumes an unchanged controller. It
does not model a physical timing path.

## How much information is useful?

For each phase grouping, the [planner](../examples/phase_admission.py)
first takes the largest finish of each kind across the phases with the
same label. It discards starts exceeding the joint limit, then minimizes
worst peer finish over the remaining starts at or after each arrival.
Subtracting arrival includes admission delay. The largest cost over all
arrivals and labels is the guarantee.

| Joint limit | Arrival only | Best one-bit label | Full phase |
|---:|---:|---:|---:|
| 145 | 66 | 64 | 64 |
| 146 | 60 | 56 | 56 |
| 147 | 56 | 56 | 56 |
| 148 | 51 | 49 | 49 |
| 149 | 48 | 48 | 48 |
| 150 | 48 | 48 | 48 |

The comparison assumes a label available at arrival. **The implemented
late sample targets only 145.** A different binary grouping may be chosen
for each limit. For example, at 148 only separating phase 3 from the rest
achieves 49. A single fixed encoding that supports every row with a
deadline-specific scheduler needs four distinct labels. Of all 52
partitions, only 01230, 01231, 01232 and 01234 achieve every optimum.
Digit position identifies phase, equal digits mean the same observation.

## Reproduce

Use a C++17 compiler, Make, Python 3.10+ and Node 18+ in the project root.

```sh
make phase-admission-check
python3 -B examples/phase_admission.py --replay 40 0 41 joint
python3 -B examples/phase_admission.py --replay 40 1 60 peer
python3 -B examples/phase_admission.py --replay 40 0 60 peer
make split-stall-check
```

The first target checks the [saved extrema](../examples/phase_bounds.js)
against the full C++ model and the independent Python event calendar. The
last target recomputes the merged search and checks the saved data. It can
take several minutes. The [split-stall workload](SPLIT_STALL.md) allows
256 read-delay masks, at most two reader resets and 109 hold schedules.
The 63 starts cover all open request edges through 94. Even the next open
edge, 95, needs at least 25 clocks of service. At the latest arrival 54
that costs at least 66, so it cannot improve any bound in the table.

The [tests](../tests/test_phase_admission.py) independently intersect
feasible start sets and replay both extrema for every start and phase.
They flip every unsampled ready bit individually and check that launch
does not change. The [panel test](../tests/phase_admission.cjs) compares
each displayed command with the C++ pulse. These are finite synthetic
bounds for a single burst. A drifting sink or an unavailable sample needs
a new policy and a new proof.
