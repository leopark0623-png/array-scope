# When one slow read is worse than eight

A matrix accelerator logs eight split-K jobs while a second client reads
eight words from the same port. The [fixed-latency schedule](DUAL_DEADLINE.md)
allows two outstanding peer reads. What happens if each takes five or six
clocks from grant to eligibility, and the controller cannot predict which?

**Changing only the burst start table removes deadline misses at 26 of
55 possible arrivals.** The cost shows up when memory is predictable.
With all reads taking five clocks, worst peer turnaround rises from 43
to 46 clocks. The port schedule and number of slots stay the same.

![Arrivals with a possible miss under all 256 patterns, by admission table](../examples/latency_jitter.svg)

[Open the interactive comparison](../trace-reader.html#latencyJitter)
locally after extracting the project. Select **Any mix of five and six**
and **Show edge 47**. Each orange column has at least one failing history.
The counts describe coverage of arrival times, not failure probabilities.

## Follow the collision

Fix the arrival at edge 47, the trace sink phase at 3 and reader resets
at 13 and 84. The original table starts the burst immediately. Each row
uses the same resets and phase. Times include the final edge.

| Peer latencies in grant order | Finish if admitted at 47 | Finish if admitted at 48 |
|---|---:|---:|
| All five | 144 | 144 |
| Only read seven takes six | **149** | 144 |
| All six | 144 | 144 |

Read seven gets a grant at 69 in the first two rows. At five clocks it
returns at 74. At six it becomes eligible at 75, when the return port is
closed. It wins round robin at 76, displacing the trace reply. The fourth
trace delivery slips from 78 to 83. The last delivery moves from 143 to
148, missing the 147-clock limit by two. Slowing every read changes the
earlier grants too, so the same collision disappears.

Admitting at 48 fixes this history. Searching again over **all** allowed
histories at that start gives a worst finish of 147, including a run at
phase 1 with resets at 62 and 76. Testing only the three rows would
overstate the margin.

## Choose a start before seeing latency

The joint limit is 147 clocks from launch. The peer limit is 65 clocks
from arrival, including admission delay. Fix round robin with request
mask `101` and return mask `1010`. Keep six trace ring words, two trace
IDs, two response credits, a registered head and first/retry delays of
12/32 clocks. The peer accepts ordered replies immediately.

For each open start s, take separate maxima J(s) for joint completion
and P(s) for absolute peer completion over five sink phases, up to two
reader resets during the active prefix and all allowed delay patterns.
For arrival t choose s ≥ t minimizing P(s) − t among starts with
J(s) ≤ 147. Break ties toward the earlier start. The [solver](../examples/latency_jitter.py)
scans backward so each arrival can reuse the best later choice. Only
the arrival indexes the resulting table.

The 63 open starts through edge 94 suffice. Two slots need at least
25 clocks for eight reads even without contention. A later start cannot
meet the peer limit for even the latest arrival, since 54 + 65 − 25 = 94.

| Table designed for | Failing arrivals with at most one slow read | Failing arrivals with any mix | Worst joint, any mix | Worst peer time, any mix |
|---|---:|---:|---:|---:|
| Five clocks only | 23 | 26 | 149 | 48 |
| At most one slow read | 0 | 7 | 148 | 48 |
| Any mix | 0 | 0 | 147 | 48 |

The last table defers admission by at most seven clocks. Arrival 25
also shows why a 47-clock peer limit is impossible here. For each open
start from 25 through 47, the [test](../tests/test_latency_jitter.py)
replays a violation of one of the two limits. Later starts already need
at least 23 + 25 clocks. This bound applies to this schedule and class
of arrival-only decisions.

## Reproduce and check

Use Make, C++17, Python 3.10+ and Node.js 18+ from the project root.

```sh
make latency-jitter-check
python3 -B examples/latency_jitter.py --collision
python3 -B examples/latency_jitter.py --replay 0 8 47 joint
python3 -B examples/latency_jitter.py --replay 8 8 47 joint
python3 -B examples/latency_jitter.py --audit --workers 4
```

The collision command holds phase and resets fixed. Replay takes the
design budget, actual budget, arrival and metric (`joint` or `peer`).
Budgets 0, 1 and 8 allow respectively 1, 9 and 256 delay patterns.

The [C++ search](../tests/jitter_search.cpp) steps the production reader.
It branches on reset before the edge and on latency immediately after
a peer grant, before the due date can affect arbitration. At the same
clock, start and phase it combines histories with identical future
behavior. Full keys compare local progress, reset count, reader and
peer counters, slot order, tag ownership and timing, arbitration turns,
held reply and active due dates. The one-delay search also distinguishes
whether the slow read was spent. Fixed ordered writes determine ring
contents. An always-ready peer leaves no buffered payload between edges.
The search records peer completion before merging, sums path counts
and retains a representative history for replay.

- The any-mix sweep represents 449,240,919 histories in 21,109,096
  state visits. Those histories share work. The smaller budgets overlap.
- An [independent Python calendar](../verify/shared_deadline.py) checks
  1,890 phase-specific extrema. Full split-K replays check 378 witnesses
  across starts, budgets and metrics, including actual trace values.
- The optional audit runs 28,753,517 unmerged C++ executions, including
  overlap. It compares both maxima and history counts per phase for
  all starts with at most one slow read and for all patterns at 47 and 48.
  It shares the reader implementation with the merged search.

These are synthetic model clocks for one burst. Peer sink stalls,
repeated bursts, other latency ranges, HDL equivalence and physical
timing remain outside this result.
