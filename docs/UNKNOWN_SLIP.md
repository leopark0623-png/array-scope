# A one-clock delay with no warning

A matrix trace and eight peer reads share memory. Can the peer still
get a response deadline when a trace sink misses a pulse at an unknown
time? With a joint deadline of **150 clocks**, the shortest guaranteed
peer turnaround is **49 clocks**, including the wait to launch. A
controller with only an arrival input attains that bound.

[Explore the launch choices](../onset.html) offline after extracting
the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Try arrival 25, phase 4, then change the peer budget from 48 to 49.

## Why the previous guarantee breaks

The [earlier controller](PHASE_SLIP.md) allowed an extra low edge at
41 only. At arrival 0 it starts at edge 6. Set phase to 2, reset the
reader at 48 and 62, delay read four by one clock and hold the first
peer reply at edges 12–14. Change just the trace sink waveform.

| First pulse delayed | First four trace deliveries | Last four deliveries | Peer finish | Joint finish |
|---|---|---|---:|---:|
| None | 22, 27, 37, 47 | 122, 132, 137, 147 | 41 | 148 |
| 52 | 22, 27, 37, 47 | 123, 133, 138, 148 | 41 | 149 |

The peer has already finished when the delay occurs. A ready pulse can
move even while no trace word is available. Checking for a slip only
on transfers would miss this case. Finish is one plus the last edge.

## An achievable bound and a reason it is tight

The [C++ rule](../src/phase_admission.hpp) launches once at the first
of these edges at or after arrival, with no dependence on sink samples.

**3, 8, 12, 18, 23, 24, 30, 33, 38, 42, 44, 48, 50, 54**

To construct the list, begin with the first uncovered arrival. Take the
latest open start whose worst joint finish is at most 150 and whose
worst absolute peer finish is at most arrival plus 49. This covers every
arrival up through that start because the absolute finishes stay the
same and the allowed peer finish grows. Repeat until arrival 54 is covered.
The tests check the compiled rule against both maxima for every arrival
and phase. Different histories can attain the two maxima.

Now give a controller access to every raw trace ready bit through the
**previous** edge. On a phase-4 run with no slip and arrival 25, it must
choose a launch edge. Every history with the first missing pulse at or
after that edge has exactly the same observations up to the decision.
The controller must therefore tolerate all those histories at that start.
These are the only eligible starts with worst absolute peer finish at
most 74 under that restriction.

| Launch | Worst joint finish | Worst peer finish | Peer clocks from arrival 25 |
|---:|---:|---:|---:|
| 26 | 151 | 70 | 45 |
| 27 | 151 | 72 | 47 |
| 29 | 146 | 74 | 49 |
| 30 | 146 | 74 | 49 |
| 32 | 146 | 74 | 49 |

Only 26 and 27 could achieve 48 or better. Both can miss 150 when pulse
39 slips and the reader resets at 66 and 80. Waiting longer cannot help.
The implemented rule picks 30. This argument assumes that arrival and
past ready are the only external observations. Reset, arbitration and
future traffic are hidden.

## How much does the joint deadline matter?

| Joint limit | Arrival alone | Phase given at the outset, no further samples | Lower bound with all previous samples |
|---:|---:|---:|---:|
| 149 | 54 | 54 | 50 |
| 150 | 49 | 49 | 49 |
| 151 | 48 | 48 | 48 |

Each entry is in clocks from arrival. The first two columns minimize
the worst peer finish over feasible starts for each input, subtract
arrival, then take the worst input. The last column repeats the phase
calculation with only the indistinguishable histories above. At 149 this
relaxation alone leaves a gap from 50 to 54. The [conditional search](SAMPLE38.md)
resolves it at 52 by checking what happens after the first missing pulse.

## Search contract

Use the [split-stall workload](SPLIT_STALL.md) with two outstanding peer
slots and a one-word output register. Keep the 101 request and 1010 return
masks, all 256 combinations of five- or six-clock read latency, 109 hold
patterns across up to two replies, zero to two reader resets and one peer
arrival on edges 0–54. The initial phase is 0–4. Pulses repeat every
five clocks. At most one scheduled pulse **after edge zero** can arrive
one clock late, shifting every later pulse with it. Inserting a low
between pulses gives the same waveform as delaying the next pulse.
Reader resets never restart the timing source.

The [search](../tests/jitter_search.cpp) branches on each eligible pulse
until the delay is spent. Within an edge and otherwise identical state,
it keeps three classes separate — no delay yet, delay before launch,
and delay at or after launch. Once delayed, future spacing depends only
on phase and absolute edge. The latter two classes differ in eligibility
for the lower bound. The final key field is available because these modes
never use the single-slow-read budget.

The table covers 63 open starts through 93. The next opening is 95.
Even without contention, eight reads in two slots require at least four
rounds of five-clock latency plus retirement, so starting at 95 costs
more than 54 clocks even for arrival 54. The reported bounds above are
unaffected by the cutoff. Treat the CLI's higher costs or infeasibility
at tighter deadlines as restricted to the enumerated starts.

## Reproduce

Use C++17, Make, Python 3.10+ and Node 18+ from the project directory.

```sh
make unknown-slip-check
python3 -B examples/unknown_slip.py --replay 6 2 joint
python3 -B examples/unknown_slip.py --replay 26 4 late-joint
python3 -B examples/unknown_slip.py --replay 30 4 late-peer
make unknown-slip-sweep
```

The [CLI](../examples/unknown_slip.py) prints the unchanged-clock control
then the witness, keeping the same response hold instructions. The
`late-` metrics include unchanged clocks and slips invisible before
launch. The [table](../examples/unknown_slip.js) stores four records per
start and phase in joint, peer, late-joint, late-peer order. Each record
contains absolute finish, two reset edges, latency mask, hold code and
delayed pulse edge. Minus one marks absence.

The fast check replays all 1,260 records through the full split-K C++
model with explicit ready bits and an [independent event calendar](../verify/shared_deadline.py).
It also enumerates 8,853 histories without merging at four start/phase
pairs with fixed five-clock reads, no peer holds and at most one reset.
The slow check recomputes the table and compares it byte for byte.
The 1,313,363,470,684 completed histories count weighted paths through
merged states, including distinct launch and phase settings. Independent
enumeration covers only the reduced subset.

These are synthetic cycle counts. Multiple slips, sustained drift, RTL
equivalence, physical timing and area remain untested.
