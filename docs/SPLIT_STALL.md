# Three blocked clocks, two different finishes

A matrix trace reader and a peer share a memory port. Can one long pause
stand in for two shorter pauses at the peer receiver? **At burst start 48,
a single pause gives a worst joint finish of 148 clocks. Two pauses with the
same total budget can take 149.** The difference matters when testing a
specific start, even though the best deadline across all arrivals stays
the same.

[Try the placement grid](../trace-reader.html#splitStall) after extracting
the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
The row picks the reply to hold for one clock, the column the reply to hold
for two. The diagonal spends all three clocks on one reply. Select a cell
or use the two menus to see the same placement with an output register.

![Only row 2, column 4 takes 149 clocks in this history](../examples/split_stall.svg)

## Why one cell changes

Freeze the burst start at 48, trace sink phase at 3, reader resets at 29
and 84 and read latencies at `5 5 5 6 5 6 5 5`. Use two read slots. With
this fixed stimulus 63 of 64 placements finish in 144 clocks. The exception
holds reply 2 for one clock and reply 4 for two. The grid counts placements,
not probabilities. Edges start at zero and completion counts the final edge.

| Event | Three clocks on reply 2 | Split across replies 2 and 4 | Split with one extra word |
|---|---:|---:|---:|
| Blocked edges | 56, 57, 58 | 56, 66, 67 | 56, 64, 65 |
| Reply 4 accepted | 66 | 68 | 66 |
| Read 6 granted | 68 | 69 | 65 |
| Read 6 returned | 74 | 76 | 72 |
| Trace word 4 delivered | 78 | 83 | 78 |
| Peer finish | 81 | 83 | 81 |
| Joint finish | 144 | 149 | 144 |

With slot retention, reply 4 must transfer before read 6 can reuse its slot.
A transfer at 68 delays that grant until 69. Six clocks later the return
channel is closed at 75. The peer wins arbitration at 76 and the trace
response moves to 78. A new trace response cannot be consumed on its
return edge, so it misses the phase-3 opening at 78 and waits until 83.
With [one extra word](OUTPUT_BUFFER.md), the fourth reply can leave its
slot while the sink is stalled. All 64 placements then finish at 144 for
this history. The register costs 32 data bits plus validity and control.

## Which delays matter?

Keep start 48, phase 3 and the first two placements in the table. Vary all
256 latency patterns, then repeat with each subset of the two reset edges.
The [paired replay test](../tests/test_split_stall.py) runs both placements
for each of the 1,024 inputs. The continuous hold always meets 148 clocks.
The split misses exactly 32 times. It requires **both resets and read
latencies 6, 5, 6 on reads 4 through 6**. The other five delays can vary
freely. Thus making read 5 faster can expose a miss. The plotted pattern
is the only failing one with just two slow reads in this experiment.
This test removes resets or retains them at their original dates. Moving
them to other dates can change the condition.

## Broader deadline check

The [search](../tests/jitter_search.cpp) uses repeating request and response
masks `101` and `1010`, round-robin arbitration, all 256 patterns of five-
and six-clock read latencies, five trace phases and up to two reader resets
during the active prefix. Each of 63 open starts has **109 hold choices**.
There is one no-hold case, 24 single holds, and 28 pairs of distinct ordered
word positions with durations (1,1), (1,2) or (2,1). A transfer must separate
the holds. Idle clocks with no valid data cost nothing.

| Storage | Starts with a larger worst joint finish | Starts with a larger worst peer finish | Tightest joint limit at peer budget 65 |
|---|---:|---:|---:|
| Two slots | 3 of 63 | 21 of 63 | 149 |
| Two slots plus one word | 0 of 63 | 0 of 63 | 146 |

The three starts are 48, 56 and 68. Each rises from 148 to 149. For each
arrival from 0 through 54 the controller can delay admission without
knowing the phase, latency pattern, holds or resets. It minimizes worst
peer finish subject to the joint limit. Peer turnaround includes that
delay. The [original search horizon](OUTPUT_BUFFER.md) still applies since
adding holds cannot improve the minimum service time below 25 clocks.
For each feasible joint limit tested from 145 to 150, the selected starts
and worst peer turnaround remain unchanged. At joint limit 149 the peer
bounds are 50 and 48 clocks respectively. The 144 and 149 in the grid are
individual replays, not the admission guarantees.

## Reproduce and check the search

Use Make, a C++17 compiler, Python 3.10+ and Node.js 18+ in the project root.

```sh
make split-stall-check
python3 -B examples/split_stall.py --place direct 2 2
python3 -B examples/split_stall.py --place direct 2 4
python3 -B examples/split_stall.py --place buffer 2 4
python3 -B examples/split_stall.py --replay buffer 147 0 peer
python3 -B examples/split_stall.py --audit --workers 4
```

Use `--place` with one-based row and column numbers. Use `--replay` with
design, joint limit, arrival and maximum (`joint` or `peer`) to see an
admission decision. The [driver](../examples/split_stall.py) regenerates
the full search by default. Pass `--workers 1` to limit parallelism.

- The merged search forks on transfers and remembers the remaining hold
  length, budget and whether the first blocked word must still transfer.
  The offered ID accounts for register ownership. Histories can merge
  only if their future choices agree.
- The [independent event calendar](../verify/shared_deadline.py) predicts
  each offer at the later of its return or one edge after the previous
  acceptance. At start 24, two returns at 30 and 32 can yield holds at
  30, 31 and 33. Charging the second hold at 32 would lose a clock.
  Full split-K replays compare grants, returns, holds, acceptances and
  deliveries for 1,260 phase-specific extrema and 128 grid runs. A periodic
  ready mask is accepted only if it reproduces the intended held edges.
- The optional [unmerged check](../tests/recovery_grid.cpp) fixes all
  latencies at five clocks at starts 24 and 93. It compares both maxima
  and history counts by phase over 13,780,949 reader runs. It shares the
  production reader. [Regression tests](../tests/test_split_stall.py)
  also reject coincident holds, excess budget and malformed stimuli.

This synthetic model covers one ordered burst. Longer pauses, more than
two interruptions, hardware timing and RTL equivalence remain open.
