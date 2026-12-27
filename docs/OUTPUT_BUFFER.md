# Can one word buy three clocks?

A matrix accelerator's trace reader and a second client share a memory port.
The second client (the peer) can have two reads in flight. When the receiver
stops accepting data, should a returned word keep its read slot?

**With a 65-clock peer turnaround limit, the tightest feasible joint limit
falls from 149 to 146 clocks with one extra word.** At the same joint limit
of 149, the worst peer time falls from 50 to 48. These are bounds for a
synthetic workload and arrival-based start policies.

![Deadline trade-off and replay of a three-clock pause](../examples/output_buffer.svg)

Extract the project and open the [offline comparison](../trace-reader.html#outputBuffer).
Vary the hold length from zero to three. The lower table replays a fixed
history. The upper table always covers all allowed pauses. A miss means
at least one arrival has no start that guarantees both limits.

## What changes on the clock edge?

The [C++ reader](../src/two_clients.hpp) can now use an ordered fall-through
register with `--peer-buffered-window`. It adds 32 data bits, a valid bit
and control logic. The read window and shared port schedule stay fixed.

- On a ready edge, an empty register lets the head pass directly to the receiver.
- On a blocked edge, an empty register captures the head. Its former slot
  can issue again on the next edge with zero configured gap. The held
  payload and position stay stable until acceptance.
- A full register can drain and capture the next head on the same edge.
  Only one word transfers to the receiver. The final word must drain before
  the peer finishes.

This separates slot release from delivery. At every edge the number of
released slots minus the number of accepted words equals the valid bit.
An ordered stream lets the model infer the stored word's index from this
count. Tracking only the outstanding reads would lose that information.

## Follow one collision

Start the burst at 24 with trace sink phase 3, reader resets at 29 and 84,
and read latencies `5 5 6 5 5 5 5 5`. The receiver stalls on edges 30–32.
Both designs see the first two returns at 30 and 32 and accept them at
33 and 34. The third request tells the stories apart.

| Design | Grant 3 | Return 3 | Second stale trace return | Peer finish | Joint finish |
|---|---:|---:|---:|---:|---:|
| Keep the slot | 35 | 42 | 44 | 59 | 149 |
| Add one word | 32 | 38 | 42 | 53 | 144 |

With retention, both slots are occupied at 32. Acceptance at 33 frees a
slot, but the request port is closed at 34. The peer wins the response
collision at 42. With the register, the first slot is free at 31 and
the next opening is 32. Read three returns before the stale response
needs the port. Matrix computation takes 92 clocks in both runs. Without
a hold, both finish together at 144. The five-clock difference in the
table applies to this history only. Edge numbering starts at zero and
completion includes the last edge.

## How the limits were established

The [previous experiment](SINK_STALL.md) allowed one missed handshake.
Here each of eight ordered reads takes five or six clocks, giving 256
latency patterns. There are 25 pause choices, either none or one hold of
one to three consecutive clocks starting on any one of eight offers.
Request and return masks repeat `101` and `1010` with round-robin arbitration.
Include five trace sink phases and up to two reader resets during the
active prefix.

For each arrival from 0 through 54, choose an open start at or after
arrival without knowing future stalls, latencies, resets or phase. For
each start the search maximizes joint finish and peer finish separately.
Discard starts above the joint limit, then minimize worst peer finish,
breaking ties in favor of earlier starts. Peer turnaround includes waiting
from arrival. Take the worst turnaround over all 55 arrivals.

Even with no contention, each slot needs at least six clocks between
grants. To issue eight reads the fourth pair can start no earlier than
offsets 18 and 19. The last return takes at least five more clocks and
counts its own edge. Service therefore needs at least 25 clocks. Waiting
more than 40 already breaks the peer limit. This leaves 63 open starts
through edge 94. The [boundary test](../tests/test_output_buffer.py)
replays a violation for every candidate at arrival 13 with joint limit
148 for retention, and arrival 40 with limit 145 for the register.

## Reproduce

Run from the project root with Make, C++17, Python 3.10+ and Node.js 18+.

```sh
make output-buffer-check
python3 -B examples/output_buffer.py --replay buffer 147 0 peer
python3 -B examples/output_buffer.py --replay direct 149 13 joint
python3 -B examples/output_buffer.py --audit --workers 6
```

The [replay tool](../examples/output_buffer.py) takes design, joint limit
(145–150), arrival (0–54) and maximum (`joint` or `peer`). A replay prints
one maximizing history for the chosen start. For example, the first
replay gives a turnaround of 56. Changing the second command's 149 to
148 should fail because no start satisfies both limits at that arrival.

- The [merged search](../tests/jitter_search.cpp) tracks the remaining
  pause, register ownership and slot state. It represents 11,325,022,511
  histories in 98,462,372 state visits for retention and 11,253,332,559
  in 62,256,682 visits with the register. Active prefix lengths can differ.
- The [independent Python calendar](../verify/shared_deadline.py) checks
  1,260 phase-specific extrema and eight demo runs against full split-K
  replays. Checks include grants, returns, held edges, acceptance and trace
  deliveries. The full model uses periodic ready signals selected to avoid
  extra effective stalls. Separate stress tests repeat stalls at depths
  one through three and check stable data, ordering and final drain.
- The optional [unmerged audit](../tests/recovery_grid.cpp) checks both
  maxima and history counts per phase over 26,375,402 reader runs. It
  uses all pause choices with fixed five-clock reads at starts 0 and 93
  and at most one slow read at 21 and 48. It shares the production reader.

The bound covers one burst and one interruption. Repeated pauses in the
stress tests do not extend the bound. Physical area, clock frequency,
power and RTL equivalence remain unmeasured.
