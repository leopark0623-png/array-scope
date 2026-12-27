# The only useful sample for a 149-clock deadline

A trace reader and a peer share memory. The peer must choose when to
start eight reads. A single ready pulse can slip by one clock at an
unknown time, shifting the rest of the pulse train. With the same
[workload and adversary](UNKNOWN_SLIP.md#search-contract), the minimum
worst peer turnaround at a joint limit of 149 is **52 clocks**.

| Information available at launch | Best guaranteed turnaround |
|---|---:|
| Arrival alone | 54 |
| Arrival and one raw ready sample at any fixed edge except 38 | 54 |
| Arrival and the sample at 38 | 52 |
| Arrival and every previous ready bit | 52 |

All times are synthetic. Turnaround includes waiting from arrival to
the final peer acceptance. Edge numbers begin at zero. A transfer on
edge 85 finishes at clock 86. A sample at edge 38 becomes usable at 39.

## See why a fixed decision fails

[Open the offline experiment](../sample38.html) from the extracted
[ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Arrival is 34 and initial phase is 3. Try both fixed choices and then
the sampled rule. Each cell below is a replay of one workload. The two
rows isolate different failure modes.

| Workload | Pulse 38 delayed, launch 39 | Pulse 38 delayed, launch 41 | Pulse 68 delayed, launch 39 | Pulse 68 delayed, launch 41 |
|---|---:|---:|---:|---:|
| Joint finish with reader resets at 65 and 80 | **150** | 145 | 145 | 145 |
| Peer turnaround with reader resets at 6 and 74 | 44 | 48 | 44 | **54** |

The first row uses five-clock reads and no holds. The second uses
six-clock reads at positions 1, 6 and 8, five elsewhere, and holds the
last reply for three clocks. The raw signal is identical through edge
37. A low at 38 selects 41 and a high selects 39. The controller never
receives the future delay location or the reset schedule.

## Why the rule works across the search

The [controller](../src/phase_admission.hpp) offers unconditional launches
at 8, 15, 23, 32, 33, 41, 48 and 54. It adds 39 only if the bit is high.
An arrival can use its own edge. Only arrivals 34 through 39 change their
decision with the bit. The observation clock runs before arrival and
through reader resets.

The [checker](../examples/sample38.py) executes the compiled controller
for 55 arrivals and 65 input descriptions each. Those descriptions are
five unchanged clocks and one possible first delayed pulse at each
edge from 1 through 60. Some generate identical signals. Later delays
share the unchanged observation prefix and remain in the timing search.

The previous [maxima](../examples/unknown_slip.js) suffice except for
phase 3 at the conditional decision.

- **High at 38.** No pulse in phase 3 has slipped before launch 39.
  The existing search over unchanged and still-unseen delays bounds
  the joint finish at 145 and the absolute peer finish at 84.
- **Low at 38.** A phase-3 pulse at 3, 8, 13, 18, 23, 28, 33 or 38
  has slipped. The [C++ search](../tests/jitter_search.cpp) fixes each
  of these eight waveforms at launch 41. The worst joint finish is 145.
  The first four cases finish the peer by 84 and the last four by 86.
  At arrival 34 the latter gives 86 − 34 = 52.
- For all other phases the unconditional maxima at 39 and 41 suffice.
  Arrivals 40 and 41 can use slot 41 regardless of the bit because
  even an absolute finish of 88 fits their later deadline.

Joint and peer maxima need not come from the same history.

## Why more observations cannot buy another clock

Consider arrival 34, phase 3, following the unchanged waveform through
edge 37. Every controller that uses only arrival and prior ready bits
must make the same choices on all extensions of this prefix up to and
including the decision at 38.

1. Starting at 35 or 36 can reach joint time 150 if pulse 88 slips.
   Starting at 38 can reach 150 if pulse 113 slips. The request mask
   closes 34, 37 and 40. Thus the controller must wait through 38.
2. Now let pulse 38 slip. Launch 39 can reach 150 as shown above.
3. With that same delayed pulse, reset at 21 and 23, use six-clock reads
   at positions 1, 6 and 8, and hold the last reply for three clocks.
   Every open start from 41 through 93 has peer finish at least 86.
   The next opening at 95 is already too late. The test replays this
   single workload at each of those starts.

This rules out 51 even with all past ready bits. To see why **only**
edge 38 helps a single-sample controller, consider its decision at 39.
Any earlier sample agrees on both branches and any later sample is
unavailable. Launch 39 can miss the joint limit on the low branch.
Waiting forces a start of 41 or later even on the unchanged branch.
At every such start there is a history that looks unchanged until
launch and finishes the peer at 88 or later. That costs at least
88 − 34 = 54. Ignoring the sample achieves 54.

## Reproduce

From the project root with C++17, Make, Python 3.10+ and Node 18+ run

```sh
make sample38-check
make unknown-slip-sweep
python3 -B examples/unknown_slip.py --replay 38 3 late-joint
python3 -B examples/unknown_slip.py --replay 41 3 late-peer
```

The first target recomputes the eight conditional searches, replays
their 16 extrema, checks all 40 candidate launches for arrival 34 and
compares the [demo data](../examples/sample38.js) with full split-K
runs. Each replay also checks an independent event calendar. A smaller
unmerged audit enumerates all 744 histories over those eight waveforms
with zero or one reset, fixed five-clock reads and no holds. The second
target regenerates and compares the underlying unconditional and
unseen-delay bounds and may take several minutes.

The result assumes one burst, one optional delay after edge zero,
the specified masks and bounded interference. No physical timing,
area, asynchronous sampling or RTL equivalence is inferred.
