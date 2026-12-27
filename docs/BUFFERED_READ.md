# When a faster matrix finishes at the same time

[Open the comparison](../trace-reader.html#bufferedRead) after extracting the
[project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Drag the trace read delay from 42 to 55. The final matrix is available
13 clocks earlier throughout the sweep. The time saved when both the
matrix and its trace are required falls to zero.

![Savings for matrix publication and full drain over 128 delays](../examples/buffered_read.svg)

## Three different events

A **spill read** retrieves a partial sum. Its response can arrive at the
buffer before the accelerator has permission to retire it. A producer
reset between those events revokes permission to update the response
register. The old response still has to leave the buffer. A separate
**trace reader** records which jobs were installed and can hold up the
accelerator when its one-word ring is full.

The [driver](../examples/buffered_read.py) launches three synthetic
2 × 4 by 4 × 4 products in panels of depth two. The second job negates
the left operand. Local resets at 35 and 88 replace the first two jobs.
The final product in row order is `[96, -39, 54, 14, 54, -39, 96, -35]`.
The two designs have four spill slots, two read credits, a 44-byte
producer payload budget and a separate single trace word with no staging.
The return mask repeats `10000000001` in local time. Writes take one clock.
Read delays are 64, 1 and 1 by job. Trace read delay D varies independently.

At D = 12, both policies issue read 8 on edge 84 and receive it on 85.

| Policy | Edge 87 | Reset on 88 | Read 8 retirement | Register immediately after retirement |
|---|---|---|---|---|
| Ordered (`split`) | Retire write 6 | Cancel buffered read | 99 | Empty |
| Bounded | Accept read 8 | No read left to cancel | 87 | Tag 8 with −53 and −5 |

The reset preserves the last accepted register contents. They cannot
satisfy a new tag. Moving the second reset across local edges 85–99
separates the two policies for **88–98 inclusive**. Reset wins on a
grant edge. A second test cancels before arrival and observes the killed
response arriving at wall edge 45 while the producer is held at local 41.

## Where the 13 clocks come from

The second job is abandoned in both runs. In the **third** job read 13
retires on local edge 142 under bounded priority and 153 in order.
At 148 the bounded run forwards a still pending store. The ordered run
needs another external read at 159. This explains why the total savings
differ from the retirement gap. The [bounded rule](BOUNDED_REPLY.md)
uses a flag per slot and extra comparisons to prevent repeated bypass.

For this workload the local installation edges are 12, 56 and 111.
A trace read issues one edge after append. A subsequent append can reuse
the ring on the return edge, and the sink consumes the registered result
one edge later. Predict the second and third wall append edges with
`B = max(56, 12 + D + 1)` and `C = B + max(55, D + 1)`.
After C the producer needs 57 clocks in order and 44 with bounded priority,
counting the append edge. The trace needs D + 2. The slower side sets
joint completion, giving a saving of `max(57, D + 2) − max(44, D + 2)`.

| D | Ordered publication | Bounded publication | Ordered finish | Bounded finish | Joint saving |
|---:|---:|---:|---:|---:|---:|
| 42 | 168 | 155 | 168 | 155 | 13 |
| 48 | 173 | 160 | 173 | 166 | 7 |
| 54 | 179 | 166 | 179 | 178 | 1 |
| 55 | 181 | 168 | 181 | 181 | 0 |
| 96 | 263 | 250 | 304 | 304 | 0 |

Edges start at zero. Publication and finish are elapsed clocks. For all
128 integer delays the C++ results match those predictions. The fixed
tails depend on these matrices, arbitration and reset positions.

## Reproduce

Use C++17, Make, Python 3.10+ and Node.js 18+ from the project root.

```sh
make buffered-read-check
python3 -B examples/buffered_read.py --delay 48
```

The test build enables `ARRAYSCOPE_BUFFERED_READ`. On every wall edge
through publication, including holds and the last drain edge, it records
buffered live and cancelled read counts, write tag (−1 for no write),
last accepted tag and both data lanes. The [audit](../verify/buffered_read.py)
uses half-open occupancy intervals split at reset and reconstructs register
history from independently checked [transactions](../verify/spill_arrivals.py).
The sweep compares each build with its uninstrumented counterpart.
[Tests](../tests/test_buffered_read.py) alter all six fields and truncate
the final sample. The trace-only tail has no producer samples.

These are synthetic model clocks. The extra flags, comparisons and debug
samples have no area or timing estimates. No HDL or board results are implied.

[Back to ArrayScope](../README.md)
