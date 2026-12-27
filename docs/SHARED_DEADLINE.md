# A shared port can be fair and still miss a deadline

A trace reader and a second client share a memory port. Each can lose at
most one consecutive open slot on either channel. Can the matrix engine,
the reader and the other client all finish within 147 clocks of launch?

**The burst's start time matters.** Immediate admission misses the deadline
for some reset histories at 35 of 55 arrival edges. A small lookup table
defers those bursts to the earliest tested start that meets the deadline.
The longest peer turnaround grows by six clocks.

[Open the arrival slider](../trace-reader.html#sharedDeadline) after extracting
the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Try arrival 30, then compare the two shortcuts.

![Worst completion falls from 150 to 147 clocks while maximum peer time rises from 65 to 71](../examples/shared_deadline.svg)

| Policy | Worst joint finish | Max admission wait | Max peer time from arrival | Arrivals with a miss |
|---|---:|---:|---:|---:|
| Immediate | 150 | 0 | 65 | 35 / 55 |
| First safe start | 147 | 10 | 71 | 0 / 55 |

The dots and diamonds are offset slightly for visibility. At each arrival,
the top and bottom panels take separate maxima. For example, the worst
immediate finish occurs at arrival 36. The longest admission wait occurs at
arrival 0, where eligibility moves to edge 10. A peer with a 65-clock
turnaround requirement would reject this policy.

## Reproduce one miss

Use Python 3.10+, a C++17 compiler, Make and Node.js 18+ from the project root.

```sh
make shared-deadline-check
python3 -B examples/shared_deadline.py --replay 30 3 24 40
python3 -B examples/shared_deadline.py --replay 31 3 24 40
python3 -B examples/shared_deadline.py --audit 4
```

The first argument after `--replay` is the earliest permitted peer start.
The remaining numbers give the sink phase and reader reset edges. Edge
numbers begin at zero. Completion includes the last edge.

| Same phase 3 and resets 24, 40 | Start 30 | Start 31 |
|---|---:|---:|
| First peer grant | 30 | 32 |
| First peer reply | 36 | 38 |
| Second discarded trace reply | 38 | 36 |
| Peer finish from launch | 81 | 81 |
| Matrix finish | 131 | 131 |
| Joint finish | 149 | 144 |

At edge 36 the peer wins the **return** channel. The cancelled read still
owns a physical ID until its reply drains. Delaying admission by one edge
moves the first grant past a closed request slot. The cancelled reply can
now drain at 36. The third trace word reaches its sink at 108 instead of
113, one sink period earlier. Neither run has a contested request grant.

The maximum after shifting to 31 is **146**, even though this example
finishes in 144. Try `--replay 31 0 21 96`. The peer wins a **request**
collision at 75 and there are no return collisions. The JSON lists winners
only where both clients wanted an open slot. Closed slots never count as
lost turns.

## How the controller chooses

- Keep the [isolated design](SERVICE_SEARCH.md) with six ring words, two
  read IDs, two credits, head retention, request mask `101` and return mask
  `1010`. The trace reader uses 12 clocks for first reads and 32 for retries.
- Offer one burst at any integer edge from 0 through 54, the last nominal
  installation edge of the eight-job split-K workload. The peer makes eight
  reads with one outstanding at a time, latency five and an always-ready
  sink. Its next request is eligible one edge after the previous reply.
  Each channel rotates priority after a successful grant.
- For every start, maximize joint finish across five sink phases and zero,
  one or two reader resets. Enumerate each reset only while its prefix
  is still running. This includes the tail after matrix publication.
- For arrival t, take the smallest start s from t through 54 whose maximum
  is at most 147. The controller needs the arrival edge only. Charge the
  peer its full finish time minus **t**, including any admission wait.
  The [fixture](../examples/deadline_shared-data.js) stores the resulting
  55 entries in `starts`. A four-bit delay per entry could encode the observed
  range of 0 through 10 in 220 bits before control logic. This is a storage
  estimate. No hardware was synthesized.

At start 30, searching all three request and six return masks at equal
bandwidth gives a best worst finish of 149. The fixture's `at30` lists all
18 maxima. This comparison holds the other resources fixed.

## Evidence and limits

The [C++ harness](../tests/recovery_grid.cpp) checks both channels for
work conservation, persistent demand and service at the next opening
after a loss. It checks ordered completion for both clients. For each
start, mask pair and phase, a [separate Python event calendar](../verify/shared_deadline.py)
checks every joint finish and the maximum peer finish. Across the 55
starts and 17 additional mask pairs at edge 30 this covers 1,901,970
reader runs. The [driver](../examples/shared_deadline.py) also runs 1,064
full split-K replays covering the no-reset case and both maxima for each
group, deduplicating identical witnesses. These check the matrix, trace
payloads, peer traffic and individual edges against the Python references.

This offline policy assumes exact timing and one bounded burst. It cannot
promise service under recurring traffic, later arrivals, different memory
latencies or additional resets. Counts of late executions depend on the
length of each reset window and do not estimate failure probability.
All timings are synthetic software model results. RTL and physical timing
remain unverified.
