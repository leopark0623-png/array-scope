# Two deadlines on one memory port

A matrix engine logs eight jobs. Another client needs eight reads from
the same port. Can the system finish within **147 clocks from launch**
and complete the second client's reads within **65 clocks from arrival**?

**One outstanding peer read falls short in all 18 fixed port schedules.
Two outstanding reads meet both limits at the original bandwidth.** At
request mask `101` and response mask `1010`, the worst peer turnaround
drops from 71 to 43 clocks. Both policies reach 147 clocks overall.

[Try both deadlines](../trace-reader.html#dualDeadline) after extracting
the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Move the arrival slider or change the joint limit. Each point is a maximum
over five sink phases and every active history of up to two reader resets.

![Worst turnaround at 55 arrivals with one and two outstanding peer reads and a 65-clock threshold](../examples/dual_deadline.svg)

## What does the extra slot buy?

| Joint limit | Minimum worst peer time with one slot, best of 18 masks | With two slots at 101 / 1010 |
|---:|---:|---:|
| 145 | Above 71 | 52 |
| 146 | 71 | 44 |
| 147 | 71 | 43 |
| 148 | 69 | 41 |
| 149 | 65 | 40 |

With one slot, keeping the peer limit at 65 costs two clocks of joint
slack. Keeping the joint limit at 147 instead costs six clocks of peer
slack. The two-slot column uses a single mask pair. Other pairs could also
work. The reader retains its six ring words, two IDs and two response
credits throughout.

The additional peer slot tracks a second in-flight read, including its
due date, data and occupancy. This overlaps memory latency. The port
still grants at most one request and one return per clock, with only two
open request edges in three and two open return edges in four. The slot
count is an architectural cost. No area or frequency estimate is implied.

## Reproduce the boundary cases

Use a C++17 compiler, Python 3.10+, Make and Node.js 18+ from the project root.

```sh
make dual-deadline-check
python3 -B examples/dual_deadline.py --audit --workers 4
python3 -B examples/dual_deadline.py --replay 1 101 1010 147 0 peer
python3 -B examples/dual_deadline.py --replay 2 101 1010 147 34 peer
python3 -B examples/dual_deadline.py --replay 2 101 1010 147 48 joint
```

Arguments are peer slots, request mask, response mask, joint limit,
arrival edge and the maximum to replay. JSON includes both sets of
transfer times. The last edge of a run counts toward completion.

- **One slot, arrival 0.** At each open start through edge 9, sink phase
  2 with reader resets at 48 and 62 forces 148 clocks. Starting at 11
  meets the joint limit but admits a 71-clock peer time at phase 1 with
  resets at 21 and 39. No later start improves that worst peer time.
- **Two slots, arrival 34.** Admit at 39. Phase 3 with resets at 38
  and 57 grants the first two reads at 39 and 42 before the first reply
  at 44. The final reply at 76 gives 77 − 34 = 43 clocks, including
  the five clocks held at admission. Joint completion here is 134.
- **Two slots, arrival 48.** Phase 1 with resets at 62 and 76 reaches
  the separate joint maximum of 147. Adding the maxima of separate
  runs would misrepresent this workload.

## How to check the search

The [previous experiment](SHARED_DEADLINE.md) selected the earliest
start meeting a joint limit. Here the [solver](../examples/dual_deadline.py)
minimizes the second client's worst turnaround. It chooses a mask pair
before arrival and a start after learning arrival, without knowing the
sink phase or reset history. The second client is always ready, reads
in order, and has a five-clock latency from grant to eligibility.

1. For each start s compute worst joint finish J(s) and worst absolute
   peer finish P(s) separately. The [C++ reader harness](../tests/recovery_grid.cpp)
   includes reset edges through the end of the running prefix.
2. At arrival t, consider starts s ≥ t with J(s) within the limit. Minimize
   P(s) − t. Scanning backwards keeps the smallest eligible P(s), breaking
   ties toward earlier starts. Once the maxima are available the scan is
   linear in starts plus arrivals. A direct search checks every choice.
3. Maximize those minima over arrivals 0 through 54. Reject a design if
   any arrival lacks a feasible start. For each rejected one-slot design
   the [tests](../tests/test_dual_deadline.py) check a failing arrival
   and replay a violating reset history for every potentially useful
   release using the [independent calendar](../verify/shared_deadline.py).

**Why the search ends.** A slot cannot be reused until the clock after
its reply. Even on an always-open port eight sequential reads take at
least 48 clocks. Two slots need at least 25 because each handles four
reads and the second cannot launch before edge 1. Searching peer budgets
through 71 and 65 therefore needs starts only through edges 77 and 94
respectively, including starts after the last arrival. Closed request
edges are equivalent to the next opening because round robin changes
priority only on grants. Deferral still counts from the original arrival.

## Evidence and limits

The sweep covers 999 combinations of start, masks and peer depth across
30,903,638 C++ reader executions. Both extrema per combination pass
independent event checks and 1,998 full split-K replays. The optional
audit compares 2,689,921 individual joint finishes and the peer maximum
per phase for 100 starts at the original masks. This covers all two-slot
starts and the one-slot starts selected at limits 146 through 149.

These are synthetic cycle-model results. A single bounded burst, fixed
latencies, reader-only resets and a known workload make this lookup
possible. Repeated bursts, changing latency, HDL behavior and physical
timing remain unverified.
