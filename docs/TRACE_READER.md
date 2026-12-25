# When the trace sink stops and memory keeps replying

[Scrub the clock trace](../trace-reader.html) · [Replay inputs](../examples/reader.txt) · [C++ reader](../src/trace_reader.cpp) · [Python checker](../verify/trace_reader.py)

The [earlier capture model](CAPTURE.md) can freeze the entire producer. Here, a reader fetches packed installation records from an append-only log. Once memory accepts a read, it will return a word even if the output has stopped. Two completed words can occupy both slots while a third word is still on its way.

![At clock 22 the unreserved reader loses job 2. The reserved reader waits until clock 24 to issue job 3.](../examples/reader.svg)

## Reproduce

Extract the project ZIP. From the project root use Make, a C++17 compiler, Python 3.10+ and Node.js.

```sh
make trace-reader-check
build/trace-reader < examples/reader.txt
```

The second command prints twelve JSON traces in four groups of three. Within each group the policies are unreserved, reserved and serial. Open `trace-reader.html` locally to inspect the same traces. IDs in the viewer start at one. Clock indices and the raw sequence numbers start at zero.

## A two-slot failure

[The driver](../examples/trace_reader.py) takes the eight checked installation records from the split-K simulation, including the final 1×1 sentinel. They become readable at clocks 5, 12, 19, 26, 33, 40, 47 and 54. First-read delays repeat 8, 10, 1. The consumer is blocked on edges 12–23 of each 28-clock period.

- At clock 13 the first response enters a slot. The sink holds it through clock 23.
- At clock 19 job 2 is still in flight. Only one slot looks occupied. The unreserved reader issues job 3, promising a third slot.
- At clock 20 job 3 returns first. At clock 22 job 2 has nowhere to go. The negative control stops on that edge.
- The reserved reader waits until the sink consumes job 1 at clock 24. It can spend the released credit on job 3 immediately.

| Consumer pattern | Unreserved | Reserved | Serial |
|---|---:|---:|---:|
| Blocked on 12–23 | Overflow at edge 22 | 66 clocks | 81 clocks |
| Blocked on 0–11 | 70 clocks | 70 clocks | 70 clocks |

The second trial changes only the phase. Both grant 16 transfers per 28 clocks. In the four-clock example the sink is always ready. The younger read returns first and occupies the only slot. Ordered delivery prevents it from leaving before the older reply arrives. Two distinct issues and two returns with positive delay and a single return lane require at least four edges to overflow from empty when the orders reverse.

## What the policies guarantee

The model has two physical request tags, one issue lane, one response lane and one ordered output. The response lane chooses the earliest due request, breaking ties by lower tag. If both mature together, the second waits in memory. Once selected, a response cannot be refused. The first issue uses the lowest available tag. A tag freed by a response becomes reusable on the next clock.

All three policies share the same payload storage. Unreserved admission counts completed records only. Serial admission additionally requires both tags to be free at the start of the clock. Reserved admission allows two outstanding reads, but counts both completed records and live reads against the slot budget.

**Invariant.** Outside reset, claimed slots equal stored words plus outstanding reads that still owe a word to this stream. Delivery releases one claim. A live response converts one claim from pending to stored. A new issue consumes one available claim. Induction from zero bounds the number of stored words by the depth, even when replies reorder. The independent checker reconstructs ownership from issue epochs and sequence sets.

An edge first handles reset, then consumes any eligible previously stored output, accepts a response and finally issues a read. A fresh return cannot bypass storage. Backpressure holds the output value and ID stable until acceptance or reset. The log continues to grow on its original clock.

### Why the final word is not a drain signal

A reader reset preserves the consumed prefix and the log. It clears buffered words, cancels outstanding work, suppresses delivery and issue on that edge, and restarts at the first undelivered record. Cancelled tags stay busy until their responses arrive. A response coincident with reset is discarded. A retry may have a different delay from the initial attempt.

In the third preset, the reader has three slots, with delays 23, 2, 7 repeating and one-clock retries. Reset at clock 60 cancels the original read for job 7 and flushes the buffered marker. The reserved reader retries both. It delivers job 8 on edge 65, yet the cancelled job 7 reply still occupies a tag until edge 79. The application sees completion in **66 clocks**. The interface is quiescent in **80 clocks**. Reusing all tags immediately after delivery could misattribute the late reply.

## Comparison and regression

The fixed study crosses four repeating delay sequences (23/2/7, 8/1, 12/11 and 2/8), two or three slots, always-ready or 16 grants followed by 12 denials, retry delays 1, 12 or 24 and a single scheduled reset on each clock from 6 through 74. A reset scheduled after a run ends has no effect. These are deterministic synthetic cases, with repeated outcomes possible.

| Result across 3,312 matched cases | Count |
|---|---:|
| Unreserved overflow | 627 |
| Reserved or serial overflow | 0 |
| Reserved marker earlier than serial | 2,861 |
| Same marker time | 451 |
| Reserved marker before all tags drain | 84 |

Summed time to marker delivery is 251,408 clocks with reservation and 319,230 with serial admission, a 21.25% reduction in this grid. This ratio compares log readers. It does not estimate matrix throughput or physical timing. The checker compares 793,074 clock samples including the unreserved runs up to their first failure. [Short-stream tests](../tests/test_trace_reader.py) run a further 13,608 combinations of latency, mask, depth, reset and policy. Directed cases cover equal due times, consecutive resets, a held marker, truncated captures, modified columns and malformed requests.

## Interface and limits

One input line contains slot count (1–32), policy (`blind`, `reserve`, `serial`), repeating ready mask (1–64 bits with at least one grant), reset count (0–64), increasing reset edges, row count (1–256), then seven integers per row. These are first readable edge, M, K, N, pass depth, first latency and retry latency. Readable edges strictly increase. All input edges are in 0–65535 and latencies in 1–256. The last row sets bit 31 of the packed output word. Bits 0–30 retain the [original field layout](CAPTURE.md). Even identical payloads can be distinguished by the terminal bit.

The output is one array per run with one row per edge. Columns are reset, issued sequence and tag, returned sequence and tag, discarded flag, offered sequence, packed word, cumulative deliveries, buffered words, claimed slots and overflow. Absent sequences and tags use −1. Counts are post-edge. A blind overflow is a diagnostic event in a valid trace. Malformed input exits with code 2.

The retained source log, tag state, sequence metadata and slot lookup have separate costs. The slot count covers only the reader's response store. This experiment assumes coherent append visibility, a durable delivery cursor, reliable memory and bounded latency. The [finite ring experiment](RING.md) adds address reuse. Memory arbitration with matrix traffic, external RTL simulation and synthesis remain open.
