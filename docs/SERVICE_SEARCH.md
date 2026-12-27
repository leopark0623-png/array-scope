# Meeting a 147-clock deadline with the same port bandwidth

An eight-job matrix workload needs to finish computing and delivering its
trace even if the reader resets twice. The sink accepts one word every five
clocks, but its initial phase is unknown. Which fixed port schedule should
the controller use?

**Keep the request mask `101` and change the return mask from `0011` to
`1010`.** With two physical read IDs and head retention, worst joint
completion falls from 152 to 145 model clocks. Both schedules provide two
return opportunities per four clocks. The second spaces them evenly.

[Try the schedule selector](../trace-reader.html#serviceSearch) in the
extracted [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Choose a request mask, compare all six return masks, then click **Best
worst case**. The table gives a reset pair that reproduces each maximum.

![Joint finish times for all six return patterns at request 101, with the winning row outlined](../examples/service_search.svg)

## Why a rotation alone falls short

Masks repeat from edge zero. Each 1 allows a transfer. The [previous
experiment](RECOVERY_GRID.md) used adjacent openings. Rotating them can
fix a particular alignment and lose the gain with a different sink phase.

| Request | Return | Phase 0 | Phase 1 | Phase 2 | Phase 3 | Phase 4 | Worst |
|---|---|---:|---:|---:|---:|---:|---:|
| 101 | 0011 | 151 | 152 | 148 | 149 | 150 | 152 |
| 101 | 0110 | 151 | 147 | 153 | 149 | 150 | 153 |
| 011 | 0110 | 151 | 147 | 148 | 149 | 150 | 151 |
| 101 | 1010 | 141 | 142 | 143 | 144 | 145 | **145** |

Each entry is the maximum joint finish across zero, one or two reader
resets. Phase p accepts at edges p, p+5 and so on. The table uses two IDs
and preserves the next registered word on reset. The four rotations of
`0011` include `1001`, whose openings touch across the period boundary.
Across all three request masks, the best adjacent schedule takes 151 clocks.
Alternating returns reduce the longest run of closed return slots from two
clocks to one. They also remove the ability to accept two replies on
consecutive clocks, a potential cost under a different workload.

## Follow one collision

At phase 1 with reader resets at 63 and 98, record 1 becomes eligible
at edge 24. Under `0011` it returns at 26. The sink samples before that
reply, so it waits until 31. Under `1010` it returns at 24 and leaves at
26. This releases a credit five clocks earlier. By edge 63 the two
schedules are cancelling different records.

| Event | Adjacent 0011 | Alternating 1010 |
|---|---:|---:|
| Cancelled reply on edge 98 | Record 5 | Record 6 |
| Last record delivered | 151 | 141 |
| Matrix publication in clocks | 92 | 92 |
| Joint completion in clocks | 152 | 142 |

The winning schedule still encounters stale responses. It reaches its
own worst case at phase 4 with resets at 30 and 44. The last reply arrives
at 142 and the sink takes it at 144, giving 145 elapsed clocks. **A third
reset at 76 pushes completion to 170 clocks.** This is a boundary example
outside the two-reset requirement.

## What was checked

The [driver](../examples/service_search.py) enumerates three request masks,
six return masks, two or three physical IDs, and two retention policies
(Head and Both). Each of 72 designs faces five sink phases. All use six
direct trace words, two live response credits, a 12-clock first read and
a 32-clock retry. The [synthetic jobs](../examples/coupled.py) and
enabled-edge installation stream stay fixed. Only the final product
completes after the earlier producer replacements.

The [C++ harness](../tests/recovery_grid.cpp) runs the production reader.
If completion without reset takes B clocks it tries each first reset
a from 0 through B−1. For a given a, it injects the second reset b only
when a < b < finish(a). A later reset cannot restart a finished job.
Each branch uses its own finish time, including trace drain. This skips
redundant inputs. Consequently the active pair counts differ across
schedules. Compare maxima against the deadline, and avoid interpreting
the counts as failure probabilities.

The full audit checked **1,876,208** C++ reader completions against the
[independent event model](../verify/reset_depth.py). In addition, **1,075**
full split-K replays checked the actual matrix computation, stalled producer,
record sequence and reader events for a worst pair per configuration and
two common counterexamples, removing duplicates. Of 72 designs, 24 met
147 clocks for all phases. The same `101 / 1010` choice reached 145 with
each tested ID count and retention policy. Two IDs and Head suffice here.

## Run it

Use a C++17 compiler, Make, Python 3.10+ and Node.js 18+. Run from the
project root. The first command rebuilds the table in memory and checks
the saved data and chart. The second also checks every finish independently.
Use one to eight worker processes for that audit.

```sh
make service-search-check
python3 -B examples/service_search.py --audit 5
python3 -B examples/service_search.py --replay 2 Head 101 0011 1 63 98
python3 -B examples/service_search.py --replay 2 Head 101 1010 1 63 98
python3 -B examples/service_search.py --replay 2 Head 101 1010 4 30 44
python3 -B examples/service_search.py --replay 2 Head 101 1010 4 30 44 --third 76
```

The replay arguments specify IDs, retention, request mask, return mask,
sink phase and reset edges. The model assumes programmable service slots
with no competing client and a full-word sink. These bounds apply to this
synthetic workload and the enumerated schedules. Hardware timing, area,
power and RTL equivalence remain unverified.
