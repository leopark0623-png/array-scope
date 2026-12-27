# How much trace storage prevents a stall?

A matrix accelerator can pause when it has nowhere to record the next job.
The design question is how many readable 32-bit words to provision before
the sink's starting phase is known. A staging register accepts a record
early but cannot serve a read.

[Open the sizing panel](../trace-reader.html#ringSize) in the extracted
[project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Start with a 32-bit sink, no stage, return mask `0011` and sink phase 1.

![The request mask 011 fits all five sink phases in three ring words](../examples/ring_size.svg)

## The missed grant

The [eight-job workload](../examples/coupled.py) installs records on local
edges 5, 12, 19, 26, 33, 40, 47 and 54. Only the last product completes.
The producer needs 92 enabled clocks. The reader has two tags and two
response slots. A granted read takes 12 clocks before it becomes eligible
to return. Each mask repeats from wall edge zero, with 1 meaning open.
The sink accepts one beat every five clocks.

For a direct three-word ring, the fourth record issues at 31. Rotating
the request mask changes its grant while preserving two openings per
three clocks. The return port is closed at 44 and 45.

| Request mask | Grant | Reply | Sink delivery | Seventh record accepted | Publication |
|---|---:|---:|---:|---:|---:|
| 101 | 32 | 46 | 51 | 51 | 96 |
| 011 | 31 | 43 | 46 | 47 | 92 |

The seventh record needs the fourth record's address at 47. Missing
the sink at 46 costs four producer clocks. With `101` a fourth ring word
avoids this stall. With `011` three suffice across all five sink phases,
reducing the ring payload from 16 to 12 bytes. This comparison fixes
the response mask. It assumes the request phase is controllable.

## A sizing rule without a depth search

The [calendar](../verify/trace_budget.py) predicts six edges per record.
It takes a fixed sequence of local installation dates. Producer holds
shift every later offer by the accumulated delay.

1. Append at the first edge satisfying the offer, one append per clock,
   and delivery of the previous occupant of that address. An address
   can be reused on its delivery edge.
2. Without staging, accept at append. With a one-word stage, accept as
   soon as the offer exists and the preceding append has happened,
   including that same edge.
3. Issue at the later of append and delivery of the record two places
   earlier. That delivery frees a credit. Its tag has already returned.
4. Grant on the next open request edge at or after issue, strictly after
   the previous grant. Apply the same rule to replies using grant plus
   latency and the previous reply. Constant latency preserves order.
5. Starting strictly after both reply and the previous delivery, count
   1, 2 or 4 ready edges for a 32, 16 or 8-bit sink. The last is delivery.

First test a single readable address separately because it serializes
requests. For two or more addresses, the two-credit limit prevents
an earlier issue even with unlimited storage. In a stall-free run the
address needed by record i is released no later than delivery of i−2.
The previous append cannot add a delay beyond that bound because both
offers and deliveries increase by at least one edge per record. Thus
all stall-free rings of depth at least two have the same issue and
delivery dates for these inputs.

Compute those dates with room for the entire stream. At each offer count
records offered through that edge minus deliveries through that edge.
The peak is a lower bound on total storage. It is also sufficient. If
a word must wait in the stage, the next offer can only fit when an
address has been released, which lets the old staged word append on
that edge. Subtract the stage from the peak and retain at least two
readable words if the single-address test failed. Two passes and a
delivery cursor give linear time and space for fixed mask limits.

## Checks and limits

Run from the project root with Make, C++17, Python 3.10+ and Node.js 18+.

```sh
make ring-size-check
python3 -B - <<'PY'
from verify.coupled import Capture
from verify.trace_budget import minimum_words
for request in ('101', '011'):
    cfg = Capture(1, 0, 12, ready='01000', sink_bits=32, service=(request, '0011'))
    print(request, minimum_words(range(5, 55, 7), cfg))
PY
```

The [sweep](../examples/ring_size.py) covers three request rotations,
four response rotations, five sink phases, three widths and two stage
choices. Each predicted depth and its smaller neighbor runs through
the C++ model and an independent clock ledger. All 360 minima avoid
producer holds. Every smaller neighbor stalls, yet **220 of 360** still
finish both tasks at the same time because the trace remains the bottleneck.
Without staging, the worst depths over all port and sink phases are
4, 5 and 7 words at 32, 16 and 8 bits respectively. These counts exclude
the separate response slots and control logic.

The [tests](../tests/test_ring_size.py) also compare 500 seeded schedules
with exhaustive depth search using the calendar. A separate C++ replay
extends the [three-job example](BUFFERED_READ.md) to delay 128 and sink
mask `10000`. With ordered spill replies, one address plus a stage and
two direct addresses both publish at 202. Their final appends occur at
275 and 145, and their joint times are 406 and 276 clocks. The single-word
finish formula cannot be applied to both. A stage can even append after
publication.

The predictor assumes an isolated reader with no reader reset, periodic
service and constant read latency. Producer replacements are allowed.
If holds change local installation dates through independent spill traffic,
recompute the dates or audit a recorded run. Depth alone does not predict
that feedback. All timings are synthetic model results. No hardware area,
frequency or physical measurements are inferred.

[Back to ArrayScope](../README.md)
