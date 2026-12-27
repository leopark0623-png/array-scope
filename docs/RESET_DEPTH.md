# Can a deeper trace ring miss a deadline?

A matrix engine writes a trace word when it installs a job. A full ring
stops the engine. A larger ring lets it run ahead, but that also changes
which reads a reader reset cancels. Here the extra word saves four matrix
clocks and **costs ten clocks overall**.

[Open the deadline panel](../trace-reader.html#resetDepth) from the extracted
[project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Use the open port, 32-clock retries, reset edge 57 and a 100-clock deadline.

![At reset edge 57 only two words meet the 100-clock deadline](../examples/reset_depth.svg)

## Follow the last two records

The [synthetic workload](../examples/coupled.py) installs eight jobs at local
edges 5, 12, 19, 26, 33, 40, 47 and 54. Producer replacements leave only
the last matrix to finish. It takes 92 enabled clocks including the earlier
jobs. A reader reset leaves the matrix and ring intact. The sink takes one
32-bit word at wall edges 1, 6, 11 and so on. Edges and record IDs start at
zero. A transfer at edge 96 therefore finishes in 97 clocks.

| Event | Two words | Three words |
|---|---:|---:|
| Record 6 issues | 51 | 51 |
| Record 7 first issues | 64 | 56 |
| In-flight records cancelled at 57 | 6 | 6 and 7 |
| Stale replies release their IDs | 63 | 63 and 68 |
| Record 6 retries | 58 | 64 |
| Record 7 retries | never | 69 |
| Records 6 and 7 delivered in order | 91 and 96 | 101 and 106 |
| Matrix finish in clocks | 96 | 92 |
| Joint finish in clocks | **97** | **107** |

With two words, four holds delay the last write until edge 58. One ID is
free then, so record 6 retries immediately. The other ID becomes reusable
one edge after the stale reply at 63. Record 7 gets the short first-read
latency of 12. Its reply at 76 waits for record 6 to return at 90.

With three words, record 7 is written at 54 and issued at 56. Both IDs
are busy when reset arrives. Both records now need the 32-clock retry
latency. Their new replies arrive at 96 and 101. The sink samples before
the reply on each edge, so record 7 must wait until 106.

Move the reset to **42** and set the deadline to **121**. Two, three and
four words finish in 121, 124 and 107 clocks respectively. A binary search
that drops all smaller depths after the three-word miss loses a valid
solution. The panel tests each depth independently.

## Size for the actual requirement

These bounds include no reset and each possible single reader reset on
edges 0 through 91. The masks repeat from edge zero. A 1 opens that port.

| Request / return | Retry clocks | Zero holds without reset, words | Reset edges where that depth stalls | Zero holds for all cases, words | Best worst-case joint clocks | Smallest depth reaching that time |
|---|---:|---:|---:|---:|---:|---:|
| Open / open | 1 | 3 | 9 of 92 | 4 | 92 | 4 |
| Open / open | 32 | 3 | 46 of 92 | 8 | 107 | 6 |
| 101 / 0011 | 1 | 4 | 16 of 92 | 5 | 92 | 5 |
| 101 / 0011 | 32 | 4 | 46 of 92 | 8 | 127 | 5 |

For example, with open ports and slow retries, a reset at 21 discards
the first word just before delivery. Its replacement reaches the sink
at 56, after all eight writes. Avoiding every hold takes 32 payload bytes.
If only the 107-clock deadline matters, 24 bytes suffice. Both designs
also need two read IDs, two response slots and control state.

## How to reproduce the bound

Run `make reset-depth-check` from the project root with a C++17 compiler,
Python 3.10+ and Node.js. The [sweep](../examples/reset_depth.py) checks
2,976 C++ executions across four port and retry settings, 93 reset choices
and eight depths. It compares the installed jobs and final matrix
`[29, 71, 111, -81, -45, -12]` against the baseline. The existing checker
audits every edge, including payloads. The new [event predictor](../verify/reset_depth.py)
takes only local dates, duration and configuration. It jumps to the next
write, issue opportunity, reply, sink acceptance or reset. It compares
writes, issues with ID, grants, replies with stale status, deliveries,
holds and completion against the C++ runs.

For zero holds, first give every record its own address. At each write
count all writes so far minus all deliveries **through that edge**. The
maximum is the required direct ring depth. Until the first blocked write,
both schedules see the same records, read credits and resets. Address
reuse after a delivery cannot change a live reply. Stale replies still
occupy an ID but their data is discarded. Thus a smaller ring must block
at the first excess, and a ring at least that large follows the reference
throughout. Once a hold occurs the schedules may diverge, so the same
argument cannot predict the best joint completion.

## Scope

This experiment uses immediate retry when eligible, two physical IDs,
two read credits, no staging, no competing client and a full-word sink.
The sweep covers one reader reset at most. Additional seeded tests exercise
multiple resets. Neither the timing nor the byte count estimates physical
area, clock frequency or measured performance. The [reset-free sizing
study](RING_SIZE.md) separately covers staging and narrow sinks.
