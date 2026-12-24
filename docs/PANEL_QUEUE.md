# How many reads should be in flight?

[ArrayScope](../README.md) · [Offline explorer](../queue.html) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

A deeper queue can hide memory latency. It also leaves fewer bytes for partial sums. On a synthetic 8 × 384 by 384 × 8 signed INT8 product, **11 and 12 slots tie at 1,049 modeled clocks** at pass depth 106. The 11-slot option leaves eight bytes free.

## Reproduce the search

Extract the ZIP and open `queue.html` locally with the examples folder alongside it. Try 8, 11 and 32 slots at depth 106, then step through reset at clock 6. To verify the data use a C++17 compiler, Make, Python 3 and Node.js in the project root.

```sh
make queue-check
python3 -m unittest discover -s tests -p 'test_panel_queue.py'
```

The [driver](../examples/queue_design.py) first searches by lower bound. It then runs the [C++ executable](../src/split_k.cpp) on **every** feasible pair, checking each matrix against Python dot products, each bound against its simulated cost and the complete set of ties. The 7,977,502 clocks in this second traversal are summaries. The ten shortlisted runs and the 96 sensitivity runs below include full event comparisons. The [viewer test](../tests/queue.cjs) visits all 3,824 settings and 13 clocks of the reset example.

## Where the extra clocks come from

Use the [same deterministic matrices](../examples/split_k.py), fixed eight-clock return delay, all grants enabled, B-first in-place refill, separate read and write ports and a 2,048-byte data budget. Reserve 16D bytes for both operand panels at depth D and 8Q bytes for Q queue slots. Keep up to 32 pairs of INT32 partial sums in the remaining space. Each missing pair requires a store and a reload at each pass boundary.

| D | Q | Queue bytes | Resident sum bytes | Spill bytes, both directions | Clocks |
|---:|---:|---:|---:|---:|---:|
| 106 | 8 | 64 | 256 | 0 | 1,232 |
| 106 | 11 | 88 | 256 | 0 | 1,049 |
| 106 | 12 | 96 | 256 | 0 | 1,049 |
| 106 | 13 | 104 | 248 | 48 | 1,054 |
| 106 | 32 | 256 | 96 | 960 | 1,168 |

The four passes have widths 106, 106, 106 and 66. At Q = 32 the extra traffic costs 120 clocks over three boundaries. One clock saved elsewhere offsets just one of them. The budget excludes tags, control, processing elements and external memory.

### Why ten simulations suffice for this grid

Enumerate integer D from 1 to 128 and Q from 1 to 32 subject to `2D + Q <= 256`. A pass of width W needs 2W eight-byte requests. A slot issued at clock zero can return at 8, install at 9 and issue again at 10. Therefore any ten consecutive clocks contain at most Q issues. The request port permits at most one issue per clock. Write `g, r = divmod(2W - 1, Q)`. The last issue cannot precede `g * max(Q, 10) + r`. Including return and installation gives a minimum fill duration of `F(W) = g * max(Q, 10) + r + 10`.

Let p be the number of passes and w[i] their widths, clipping the final pass. Start with the cold fill. Subsequent fills can overlap only their preceding mesh pass, whose wavefront takes W + 14 enabled clocks. Charge the larger duration in each overlap window. Add the final wavefront, 32 merge clocks per pass, 32 output transfers and unavoidable spill transfers.

```text
bound = F(w[0])
      + sum(max(w[i] + 14, F(w[i+1])) for i in range(p-1))
      + w[p-1] + 14
      + 32 * (p+1)
      + 2 * (p-1) * max(0, 2*D + Q + 32 - 256)
```

This ignores delays from still-live addresses. Those delays can only increase the cost. Visit candidates in increasing bound order and stop when the next bound is **strictly greater** than the incumbent. Equality still permits a tie. This excludes 3,814 points while retaining both winners. The bound is specific to this grid and service contract.

At a fixed depth of **104**, sweeping all 32 queue sizes gives the following sensitivity check. The table reports the smallest Q attaining each minimum.

| Ports | Delay sequence | Response ready | Q | Clocks |
|---|---|---|---:|---:|
| Separate | 8 | 1 | 11 | 1,052 |
| Separate | 13,2,8,1 | 101 | 10 | 1,417 |
| Shared | 13,2,8,1 | 101 | 17 | 1,680 |

## Replay a response that crosses reset

```sh
make build/split-k
echo '1 10 1 9 64 1 1 1 6 1 2 3 4 5 6 7 8 9 10 11 1 2 3 4 5 6 7 8 9 10' | ./build/split-k --refill dual --queue 4 7,1,3,1 001
```

Use the [split-K input format](SPLIT_K.md#reuse-the-executable). The three queue arguments are the slot count (1–32), a repeating list of 1–32 integer delays (1–64 clocks each) and a repeating response-ready mask (1–32 binary digits including a one). Use `dual` or `shared`. Omit the queue option to reproduce [immediate refill](REFILL.md).

- **Issue.** A granted read reserves eight bytes even for a short beat. Snapshot immutable operands at issue. Pack each side separately, A then B on cold start and B then A on refill. Request ordinals restart at zero per panel pair and index the delay list. Masks follow absolute clock time.
- **Return.** Offer the earliest due response, breaking ties by ordinal. Hold its ID and payload until ready. Count accepted bytes even if the job has been cancelled.
- **Install.** Choose the lowest eligible buffered ordinal. A newer beat can bypass an older beat whose destination remains live. Every old byte must have been consumed on a previous enabled mesh edge. Shared ports give vector reads priority on the affected side. Dual mode separates reads from writes.
- **Timing.** One issue, one return, one install and a mesh advance can coincide. Decisions use pre-edge state. A newly accepted beat waits until at least the next edge to install. A freed slot becomes available on the next edge.
- **Reset.** Cancel buffered data, freeze the mesh and drain outstanding responses without writes before restarting. This avoids reusing an ordinal while an old response can still arrive. It assumes a reliable finite return for every accepted request.

The trace records normal queue clocks as Q and drain clocks as D. Absent IDs are −1. X retains the reset format. A queue wait counts a non-reset clock with no advance, issue, acceptance or install.

```text
[kind, target_K_offset, mesh_step, advance, request_id, send,
 response_id, accept, install_id, slots_used_before, payload]
```

Request 1 returns before 0 on clock 2. Response 3 stalls at 4 and is accepted at 5. Reset at 6 cancels that buffered beat. Responses 2 and 0 drain at 8 and 11. The job restarts at 12 and returns **440**. The [regression](../tests/test_panel_queue.py) marks the discarded beat as installed at clock 8 while preserving 440. The comparator rejects the changed trace at that clock.

The [C++ queue](../src/panel_queue.hpp) computes the last use of each destination from the old layout. The [Python reference](../verify/panel_queue.py) independently enumerates consumed addresses on enabled steps and schedules returns with a priority queue. Tests interrupt each clock of a stalled, spilling case in both port modes.

The model covers one output tile, [repeated resets](RESET_TRAIN.md) and delayed operand reads. Partial-sum transfers, merges and output writes remain serial. No RTL timing, device measurements, synthesis results or general speedup follow from these simulations.
