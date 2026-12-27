# When one stalled handshake costs five clocks

An eight-read burst shares memory with the trace reader of an integer
matrix engine. Can the [variable-latency policy](LATENCY_JITTER.md)
still meet a 147-clock joint deadline if the peer receiver misses one
transfer? **At 20 of 55 arrival times, a miss becomes possible.** A
different admission table restores the deadline without adding storage
or port openings. The worst peer turnaround increases from 50 to 56
clocks under the same stress, within its 65-clock limit.

[Hold any of the eight replies](../trace-reader.html#sinkStall) in the
offline demo. Extract the project before opening the HTML file.

![Two slots per burst with the sixth reply held for one edge](../examples/sink_stall.svg)

## Read the timeline

The burst arrives at edge 21. Its latencies in grant order are
`6 5 6 5 5 5 5 6`. Fix trace sink phase 1 and reader resets at 47
and 102. The first two runs start at 21. The third starts at 24.

| Run | Reply 6 returns | Receiver accepts it | Last request grant | Joint clocks |
|---|---:|---:|---:|---:|
| Always ready | 50 | 50 | 51 | 147 |
| Hold reply 6 | 50 | 51 | 53 | 152 |
| Hold reply 6, protected start | 50 | 51 | 53 | 142 |

On edge 50 the shared port completes the return. The receiver can still
decline the word. Its slot must retain the ID and payload until acceptance.
Accepting at 51 frees that slot for reuse at 52. The request port is
closed then, so read eight waits until 53. It wins a return collision
at 60 and pushes a stale trace response to 62. The sixth trace delivery
slips from 96 to 101. The reset at 102 cancels the same two trace
requests in both runs, but the last stale reply drains at 114 instead
of 108. The final trace delivery moves from 146 to 151. Each finish includes its last edge.

Delaying admission changes earlier contention as well. In the third run,
trace words three and four arrive at 36 and 41 instead of 41 and 46.
The 142-clock finish describes this one history. The protected table
still needs up to 147 clocks across all histories.

## Compare the policies

A start depends only on arrival. The original table assumes an always-ready
peer. The protected one includes zero or one missed transfer at any of
eight positions. All runs use 256 five/six-clock latency patterns, five
trace sink phases, up to two reader resets during the active prefix,
two outstanding peer slots and round robin masks `101` and `1010`.

| Receiver | Admission table | Worst joint | Worst peer from arrival | Arrivals with a possible miss |
|---|---|---:|---:|---:|
| Always ready | Original | 147 | 48 | 0 |
| Always ready | Protected | 147 | 54 | 0 |
| One stall allowed | Original | 152 | 50 | 20 |
| One stall allowed | Protected | 147 | 56 | 0 |

These are separate maxima. Counts describe arrival coverage, not
probabilities. Only arrivals 0–6, 15–21 and 49–54 change starts.
Maximum deferral grows from 7 to 12 clocks.

For each of 63 open starts, the [solver](../examples/sink_stall.py)
maximizes both completion times separately. It discards starts that
can exceed the joint limit, then minimizes worst peer completion over
remaining starts at or after arrival. **56 is tight for this policy
class.** At arrival 49 the protected table starts at 59 and can finish
the peer at 105. The [test](../tests/test_sink_stall.py) replays a
violation of joint 147 or peer 55 for every open start from 49 to 79.
Any later start already needs at least 31 clocks of waiting plus 25
clocks of service.

## Reproduce

Use a C++17 compiler, Make, Python 3.10+ and Node.js 18+ in the project root.

```sh
make sink-stall-check
python3 -B examples/sink_stall.py --replay old 21 joint
python3 -B examples/sink_stall.py --replay safe 49 peer
python3 -B examples/sink_stall.py --audit --workers 4
```

Replay selects the table, arrival (0–54) and maximum. It prints grants,
returns, held edges, acceptances, resets and trace deliveries. Changing
the table can change the maximizing history. Use the demo to compare
the same stimulus instead.

- The [C++ search](../tests/jitter_search.cpp) forks an effective stall
  by repeating a transferring edge from its pre-edge state with peer
  ready low. Idle low edges cannot change the state. It tracks filled
  slots, ordered ownership and whether the stall was spent. The retained
  payload must match the sequence number and transfer on the next edge.
  The search represents 4,056,526,594 histories in 54,440,538 state visits.
- The [independent event calendar](../verify/shared_deadline.py) separates
  return from acceptance and reserves capacity through acceptance. It
  checks 630 phase-specific extrema and 18 demo runs against full split-K
  replays, including grant, return, acceptance and trace delivery edges.
  The full model takes a periodic ready input. Each replay chooses a
  period with no other effective stall and checks the exact held edges.
- The optional [unmerged audit](../tests/recovery_grid.cpp) compares both
  maxima and history counts by phase across 62,030,279 reader executions.
  It covers all patterns at start 21, at most one slow read at 24 and
  fixed five-clock latency at 0 and 93, each with all nine hold choices.
  It shares the production reader with the search.

This synthetic experiment covers one ordered burst. Consecutive stalls,
multiple bursts, hardware timing and RTL equivalence remain unverified.
