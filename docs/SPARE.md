# Can an idle request slot save a read?

After a cancellation, should the accelerator wait for the outstanding writes
or start the next job? At reset edge 17 the [original experiment](SPILL_SOURCE.md)
gives the controller exactly the same events and replies in these two cases.
The new job's write latency is still unknown.

| Write delay, old / new | Overlap | Drain | One-copy control | Two copies |
| --- | ---: | ---: | ---: | ---: |
| 6 / 1 | 72 | 76 | 72 | 64 |
| 6 / 4 | 76 | 66 | 76 | 64 |

A deterministic choice between overlap and drain from that prefix must lose
one comparison. Instead, start the new descriptor early and make a decision
each time a store returns. Keep the data in its request slot if space permits.

![At delays 6 and 4, two copies take 64 clocks and avoid two reads](../examples/spare.svg)

## Replay both outcomes

Extract the ZIP, open [the trace reader](../trace-reader.html#spare) locally
and select **Avoid two reads**, then **Fewer reads, slower**. Move the slider
to compare other cases. The page reads saved C++ results offline.
To rerun them from the project root, use Python 3.10+, Make, a C++17
compiler and Node.js 18+.

```sh
make spare-check
python3 -B examples/spare.py --case 0 0 6 4
python3 -B examples/spare.py --case 0 2 4 4
```

Arguments select the mask and shape by zero-based index, then the old and
new write delays. The command prints the output, reload sequence and
post-edge slot history. A missing tag is printed as −1. To regenerate the
fixtures intentionally, run `python3 -B examples/spare.py --write` followed
by `node tests/spare.cjs --write`.

## What occupies a slot?

The [controller](../src/posted.hpp) uses the existing posted-write interface.
Overlap and drain retain one clean copy and can favor a full pair over a
clipped tail. The one-copy control (`unused`) removes that width preference.
The new `spare` mode follows the same admission rule with two positions.
Both controls start early. Each copy holds up to two signed 32-bit words.

1. On a reload, forward a matching live write (**Y**) or consume a clean
   entry (**K**) before processing the reply on that edge. A miss issues
   an external read (**R**) subject to address and capacity checks.
2. A returned store may remain in a free position unless it was already
   forwarded or cancelled. Keep the two oldest eligible returns. Either
   position can hit. A reset drops both copies.
3. A new store invalidates its matching clean entry. Requests always take
   precedence over clean entries, reclaiming the younger one first.
   Pending requests plus retained copies must fit in the request table.

At 6 / 4, tags 2 and 3 retire at edges 42 and 44. Both are available at
the end of 44. Hits at 46, 49, 57 and 60 replace the original **KRKR**
path with **KKKK**. All four schedules publish `[90, -37, 6, -23]`.

The original scratch budget stays at 28 bytes, including three 8-byte
slots and four operand bytes. Output staging costs another 16 bytes.
No extra payload bytes are charged because a clean slot cannot also hold
a request. If each physical slot retains its address, width and data, a
second nullable slot index needs two bits for three IDs and empty. Budget
an additional address comparison, selection and eviction logic as well.
These may affect clock frequency. C++ optional records and debug logs are
host storage. This is a model, with no synthesis or device measurements.

## Where it helps and where it hurts

Each cell below gives total clocks / physical partial-sum reads across a
group. The last column compares two copies with the original overlap policy.

| Changed inputs | Cases | Overlap | Drain | One-copy control | Two copies | Faster / equal / slower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 366 | 35018 / 242 | 39086 / 122 | 35018 / 242 | 33744 / 0 | 121 / 245 / 0 |
| Reply mask | 105 | 8389 / 65 | 9427 / 66 | 8389 / 65 | 8123 / 0 | 36 / 69 / 0 |
| New job shape | 105 | 17012 / 761 | 18007 / 728 | 16981 / 744 | 16026 / 507 | 70 / 28 / 7 |
| Both | 315 | 49968 / 2187 | 53410 / 2211 | 49962 / 2185 | 46976 / 1534 | 217 / 98 / 0 |

The [generator](../examples/spare.py) cancels a 1 × 3 by 3 × 3 job one
edge after its clipped write. Two old replies remain outstanding. The
shared reply masks are `101000`, `1100`, `1000100` and `10101`. The new
jobs use (M, K, N, panel depth) of (2,3,2,1), (2,5,3,2), (3,4,3,1) and
(1,7,5,1). Scratch is 24 + max(4, (M + N) × depth) bytes per case.
An external reload takes three clocks before arbitration.

The first mask and shape use old delays 4 through 64 and new delays
1, 4, 8, 12, 20 and 32. Each other combination uses old delays
4, 6, 9, 13, 23, 41 and 64 and new delays 1, 4, 7, 12 and 25.
These are synthetic stress cases selected to preserve the collision.
The totals depend on this grid and do not predict workload frequencies.

All seven regressions occur with `101000`, (3,4,3,1) and new delay 4.
At 4 / 4 an early hit on address 0 at edge 100 changes the subsequent
request order relative to reply opportunities. The final read issues at
168 instead of 165 and returns at 174 instead of 168. There are still
15 reload operations. Two fewer go to memory, yet blocking read waits
(**J**) rise from 59 to 65. Completion takes 178 clocks instead of 172.
The largest saving across all groups is 45 clocks and the largest loss is six.

## How to detect a false improvement

The Python [calendar](../verify/posted.py) predicts events and values.
The [source checker](../verify/spill_source.py) checks each selected word.
A separate [occupancy replay](../verify/spare.py) reconstructs slot ownership
from accepted requests, hits, resets and replies and checks the C++ probe
on each transition. Each of the 891 cases runs all four policies and
repeats the two-copy run without instrumentation. The [tests](../tests/test_spare.py)
also inject invalid occupancy samples and exercise 96 seeded schedules
with stalls, two resets and one to five slots. These checks cover one
spill bank and serialized external loads. They establish software behavior
only. The timing impact of extra combinational logic remains open.
