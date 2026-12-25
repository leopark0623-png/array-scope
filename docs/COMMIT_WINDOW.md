# Which job reaches the consumer?

[ArrayScope](../README.md) · [Offline timeline](../duplex.html#commit) · [Graph](../verify/reset_graph.py) · [C++ replay driver](../examples/commit_window.py)

Move one reset by a single clock and two correct controllers can deliver different values. Before comparing latency, check **which job each consumer received**.

![At clock 16 eager has already delivered job 1. Timeout 2 accepts the reset and delivers job 2 at clock 33.](../examples/commit.svg)

## Reproduce

Use a C++17 compiler, Make, Python 3 and Node.js in the project directory.

~~~sh
make commit-window-check
python3 -B examples/commit_window.py --reset 10
python3 -B examples/commit_window.py --reset 15
python3 -B examples/commit_window.py --reset 16
make commit-window-audit
~~~

Extract the project ZIP and open [duplex.html](../duplex.html#commit) locally. The publication panel replays 40 pairs of recorded C++ traces. Move the second reset from clock 2 through 21 and switch the consumer between always ready and ready on clocks 4, 9, 14, 19 and so on. The shortcut buttons use the transfer clocks **without** a second reset. To regenerate the traces and figure, run `python3 -B examples/commit_window.py --write` then `node tests/commit_window.cjs --write`.

## What changes at clock 16?

Two tags share a round-robin setup port. Both reads take two clocks, with service mask `01011` starting at clock zero. The delayed policy waits for feedback or a two-clock timeout before issuing the second read. Reset X at clock 1 replaces the original work with job 1, a signed scalar product of −128 × 127. The next accepted reset starts job 2, computing 127 × 127. Subsequent jobs alternate these inputs.

G handles setup, I activates the descriptor, A and B load operands, T and M cover computation, and C stages four bytes. A held output appears as w. Only a ready transfer V ends the run. X wins on the very edge that would have transferred the output. Once a controller has delivered its result it stops sampling resets.

| Consumer | Second X | Eager job @ clock | Timeout 2 job @ clock | Interpretation |
| --- | ---: | --- | --- | --- |
| Always | 10 | 2 @ 23 | 2 @ 28 | Both return 16,129. The five-clock penalty exceeds the budget. |
| Always | 15 | 2 @ 28 | 2 @ 28 | X cancels the eager transfer and discards four bytes. |
| Always | 16 | 1 @ 15 | 2 @ 33 | Eager delivered −16,256. Only the delayed side accepts X. |
| Always | 18 | 1 @ 15 | 2 @ 33 | X cancels the delayed transfer. |
| Always | 19 | 1 @ 15 | 1 @ 18 | Both runs ended before X. |
| Every fifth | 16 | 2 @ 34 | 2 @ 34 | Eager was holding a result. Both accept X. |
| Every fifth | 19 | 2 @ 34 | 2 @ 34 | X cancels both ready transfers. |

The two values at X = 16 follow from different accepted jobs. Subtracting 15 from 33 would mix two workloads. Even equal output words would be insufficient to establish that the jobs match.

## How the search works

Start with the 90 delayed settings retained by the [short-gap check](RESET_GRAPH.md). Keep its first X at clock 1–4, before the original workload activates. After that, allow every positive gap between resets. Explore pairs of post-reset ports by breadth-first search. Each state stores the phase modulo five, the arbiter preference and the pending tags in service order with remaining delay. Overdue replies retain their relative order. The selected sink periods divide five, so the phase captures both service schedules.

For each side, predict the uninterrupted span from the last X to its transfer. During setup, replacing an edge with X cancels that edge's service but lets outstanding replies age. The final reply leaves the port empty. From activation through a held output there is no spill traffic, and X clears execution and staging. Thus every cut in this scalar tail has the same empty port, with phase advancing. Absolute job numbers and operand signs affect the value check but cannot change this timing.

Let a and b be the shorter and longer spans. For a gap g, use these cases.

- **g ≤ a** — both sample X. Follow the paired successor, including equality.
- **a < g ≤ b** — only the slower side samples X. Record a generation difference and stop pairing. Further replacements cannot restore the completed generation.
- **g > b** — both already published. Compare the original spans, as when there are no more resets.

## Results for synthetic inputs

| Output ready mask | Paired states | Common reset transitions | Settings above +3 | Settings allowing different jobs | Largest same-job penalty |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 18,760 | 308,845 | 35 of 90 | 50 of 90 | 5 clocks |
| 00001 | 18,760 | 346,365 | 50 of 90 | 50 of 90 | 5 clocks |

The two settings columns count configurations with at least one witness, so the two failure criteria overlap. For the always-ready sink, 55 settings meet the latency budget but only 40 always agree on the job. A tighter consumer schedule can hide a difference for one reset sequence and amplify it for another. The search changes no issue policy.

The full audit compares each projected transition with a prefix of a C++ trace, reusing 6,900 distinct local suffixes per sink across paired states. It checks the incoming port, the execution sequence, each held transfer and the successor after replacing an edge with X. For minimum and maximum penalties in each setting, additional C++ runs inject actual resets at a, a+1, b and b+1. A separate Python reference checks events, history, publication and signed results. The tests also try all 31 nonempty five-bit sink masks on a selected three-reset path and reject a corrupted handshake.

These are model clocks. Reachability covers finite reset sequences under the stated conditions. Concrete replay is limited to 256 resets per invocation. The graph counts transitions, not independent simulation runs. It excludes outstanding spill writes, larger replacement tiles and continued work after the first transfer. No RTL timing, area or hardware measurement follows from this experiment.
