# What does a registered memory grant cost?

A decision register separates the choice of a request from its first payload beat. A simple implementation spends an idle clock on every decision. Can the arbiter choose the next packet while the last beat is still on the wire?

At **two entries and four bytes per clock**, overlapping those operations saved **9.47%** of aggregate clocks versus serial selection. It still needed **4.49%** more clocks than same-edge selection. The comparison uses 962 synthetic inputs with a deadline guarantee under all three designs. Overlap beat serial on 939 inputs and lost on 23.

![Occupancy after each edge. At clock 32 two cancelled requests block the two-entry overlap design. Adding an entry leaves space for a live request.](../examples/registered.svg)

## Reproduce a 15-clock regression

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). From the project root, use Make, C++17 and Python 3.10+.

```sh
make build/watch
build/watch <<'CASES'
2 37 1010101 9 23 pool double 20 1 11 1 greedy 3 2 extra 9 mesh shift 0 serial 2 4
2 37 1010101 9 23 pool double 20 1 11 1 greedy 3 2 extra 9 mesh shift 0 overlap 2 4
2 37 1010101 9 23 pool double 20 1 11 1 greedy 3 2 extra 9 mesh shift 0 overlap 3 4
CASES
python3 -B -m unittest discover -s tests -p test_registered.py -v
python3 -B examples/registered_study.py --check
```

All three end lines carry the same nine signed outputs. Publication takes **136, 151 and 136 clocks** respectively. The plot stacks entries by cancellation state, independent of physical slot number. Each column shows the state after that edge. A dark mark below the stack indicates a queue wait.

1. At clock 20 the overlap design grants the next read while sending the current packet. Serial waits until 21 to grant. Both issue a slow read at 20.
2. At 21 the overlap design transfers its second original and issues another slow read. Serial consumes a replay copy instead. Its original returns later.
3. Reset at 23 cancels two requests on each side. Serial drops one at 25. Both overlap requests issued in the slow window and become ready at 57.
4. The replacement job wants to issue at 32. Serial has room. Overlap waits at every clock from 32 through 57. Its first stale handshake at 58 frees an entry for issue on that edge. First collection moves from 34 to 62.
5. Overlap recovers some time later. The change in [final-job costs](OLDEST.md) is +17 queue waits, +5 ID reuse waits, −6 credit waits and −1 drain clock. The sum is +15.

Holding the schedule fixed and adding a third entry lets overlap issue at 32 and collect at 34. Across the [23 inputs selected for a loss at depth two](../examples/registered_depth.csv), the third entry reduced overlap time on 17 and left six unchanged. At depth three, 16 of those 23 beat serial at the same depth, one tied and six still lost. This subset deliberately selects bad cases and cannot predict the average benefit of another entry.

## Three timing contracts

The [probe](../tests/watch.cpp) accepts three alternatives after `mesh shift P`. They share the same oldest-ready order, queue capacity D, payload width B, nonpreemptive serializer, Greedy return policy in the study and two read credits. D and B each range from 1 to 4.

| Suffix | Decision condition | First beat | Minimum spacing for one-beat packets with ready work |
| --- | --- | --- | --- |
| `oldest D B` | Link idle | Same clock | 1 clock |
| `serial D B` | Link idle | Next clock | 2 clocks |
| `overlap D B` | Link idle or transmitting its last beat | Next clock | 1 clock |

A registered decision reserves an existing entry. It adds no payload capacity. One possible implementation with stable slots stores a valid bit and an index of ceil(log₂ D) bits. Overlap also needs a last-beat indication available to the selector. At depth one the next read cannot be waiting alongside the current packet, so the two registered designs give identical traces.

A `grant tag slot sequence` at t must match `select` at t+1. A grant and selection printed on the same edge describe **different packets**. Grant appears first in the trace. Selection precedes the first `beat`. Consumer reset suppresses issue and return on that clock. Memory keeps its reservation, packets and current transfer. A completed packet awaiting READY occupies capacity without holding the serializer.

**Waiting bound.** Let L = ceil(4/B), the maximum packet length in beats. Once a source is ready, at most D − 1 other packets can go ahead. A younger packet can precede it only if already granted or transmitting. New arrivals cannot displace it. Each competitor occupies at most L transfer clocks. Serial adds at most one grant clock per competitor, and both registered modes add one clock for the target's decision. Overlap can grant on the previous packet's last beat. Conservative bounds from readiness to first beat are therefore (D − 1)L for direct, 1 + (D − 1)(L + 1) for serial and 1 + (D − 1)L for overlap. These bounds assume continuous memory service and exclude the wait for issue, source delay and return backpressure.

## Paired measurements

The [generator](../examples/registered_study.py) reuses the [1,188-input panel](QUEUE.md#comparison-on-common-inputs) across eight configurations and three modes, for 28,512 C++ captures. The [independent Python model](../verify/watch.py) carries a booked request and consumes bytes each clock. [C++](../src/stream.hpp) reserves a start and end clock. The checker compares all events through drain or rejection. Separate checks recover packet lengths from original handshakes, verify grant identity and per-packet byte continuity, and check the waiting bounds. [Tests](../tests/test_registered.py) include consecutive resets on grant and first beat, corrupted IDs, held returns and malformed inputs.

| Entries | B/clock | All admitted | Direct clocks | Serial clocks | Overlap clocks | Overlap vs serial, faster / tied / slower |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 4 | 914 | 104189 | 135829 | 135829 | 0 / 914 / 0 |
| 2 | 1 | 996 | 156383 | 189304 | 162157 | 996 / 0 / 0 |
| 2 | 2 | 953 | 117112 | 142961 | 122452 | 950 / 1 / 2 |
| 2 | 4 | 962 | 110408 | 127440 | 115369 | 939 / 0 / 23 |
| 3 | 4 | 1103 | 127147 | 146733 | 133056 | 1095 / 2 / 6 |
| 4 | 1 | 1116 | 176365 | 212807 | 181512 | 1116 / 0 / 0 |
| 4 | 2 | 1112 | 138218 | 168269 | 144331 | 1112 / 0 / 0 |
| 4 | 4 | 1122 | 129686 | 149659 | 135672 | 1114 / 2 / 6 |

Timings use the intersection **within each row**. Changing the first two original handshakes can change the [copy deadline guarantee](GUARANTEE.md). At depth two and width four, another 43 inputs qualified only with registered selection and 183 qualified with none. An unproven case has no timing score. See [admission combinations](../examples/registered_admission.csv), [worst cases and commands](../examples/registered_cases.csv) and [totals](../examples/registered.csv). The adjacent_starts column counts overlap packets starting immediately after the preceding packet's last beat.

**Clock-rate tradeoff.** For the 962 matched inputs, equal elapsed time requires an overlap-to-direct frequency ratio of 115369 / 110408 ≈ 1.04493, assuming the same external timing in clock units. This is a break-even calculation. The model supplies no evidence that either design can reach a particular frequency. Real memory latency may also change in cycles. The experiment uses a synthetic 2 × 2 mesh with fixed delays. RTL equivalence, physical area, timing closure and board measurements remain open.
