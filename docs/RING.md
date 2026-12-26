# Reusing a trace address while a read is outstanding

[Replay the four cases](../trace-reader.html#ring) · [Input lines](../examples/ring.txt) · [C++ reader](../src/trace_reader.cpp) · [Independent checker](../verify/trace_reader.py)

The [retained log](TRACE_READER.md) keeps every installation record. This experiment gives the writer a finite ring and lets the reader reset while memory is still replying. A useful distinction emerges. **A delivery frees the address. Only a response frees the tag.** This depends on the reset and memory contract below.

![The cancelled request for job 1 samples job 3 at clock 20 in the commit run. The sink has already accepted all three jobs.](../examples/ring.svg)

## Reproduce

From an extracted project ZIP with Make, C++17, Python 3.10+ and Node.js, run

```sh
make ring-check trace-reader-check
build/trace-reader --ring < examples/ring.txt
```

Open `trace-reader.html` locally and choose **Finite storage**. The 12 JSON traces from the second command are grouped by example, then by policy in table order. The viewer counts jobs from 1. The wire format counts from 0. Clock indices start at 0 in both.

| Policy | Permission to overwrite the oldest record | Risk or cost |
|---|---|---|
| Pin | Delivered, with no pending read to the address | Even a cancelled request can hold up the writer |
| Commit | Delivered to a ready sink | Requires durable delivery state and reliable cancellation |
| Early | Read issued | Unsafe control. A live reply or a retry can see a newer record |

## What the clock means

1. Determine available tags from the previous edge. Reset cancels outstanding reads, drops buffered data and rewinds the issue cursor to the first undelivered job. It leaves the producer, delivered count and occupied tags intact. Otherwise the sink can accept the registered head.
2. The oldest due read samples memory before any write, with lower tag breaking ties. A cancelled response retires its tag and cannot enter a response slot. A live response uses the sampled word, even in a deliberately broken run.
3. At most one due producer record can append. If blocked, it waits without loss. A delivery or a cancelled return on this edge can remove a write restriction. Early uses the issue cursor before the next launch.
4. A new request can see this write. It needs a tag free at the start, a reserved response slot and no reset. The model runs until all logical deliveries and returns finish, even if the unsafe policy emits a false marker.

For capacity C, writing sequence w replaces w−C. Commit requires w−C to be strictly below the delivered count. Every live read and every possible retry targets a sequence at or above that count. A cancelled read can therefore observe overwritten bits safely **only** because it retains its original tag and gets discarded unconditionally. The sequence stored alongside each word is verification metadata. It never selects which data to forward.

## Three small witnesses

- **Two wraps.** The only address holds job 1 at clock 0. Reset at 1 kills a 20-clock read. A spare tag retries at 2. The response at 3 allows delivery at 4. Commit writes jobs 2 and 3 at 4 and 6. Job 3 reaches the sink at 8. At 20 the old request sees job 3 and is discarded. Pin delays the second write until 20. Marker delivery takes 9 versus 25 clocks, while full drain takes 21 versus 25.
- **Equal bits.** Early overwrites job 1 with job 2 at clock 1. The first response at 2 reads 8,650,785, exactly the expected word, from the wrong job. All three policies deliver the same stream in eight clocks. Comparing only the output would miss the error.
- **False marker.** Early replaces the first record on the response edge. The reader has a copy, but reset erases it one edge later. A retry reads the terminal job at clock 4. With ready mask `00001`, the sink accepts two marked words. Releasing on response alone would also fail this example.

## Matched workload

The [driver](../examples/ring.py) replays eight checked split-K installation events. It varies capacity (1, 2, 3 or 8 words), first latency pattern (23/2/7, 8/1 or 12/11), ready pattern (always or 16 on, 12 off), retry delay (1 or 12) and one reset at each edge from 6 through 64. Every policy uses two tags and two response slots.

| Across 2,832 cases per policy | Pin | Commit | Early |
|---|---:|---:|---:|
| Runs with a cancelled read seeing a different owner | 0 | 311 | 939 |
| Runs with a live read seeing a different owner | 0 | 0 | 1,504 |
| Runs with changed accepted words | 0 | 0 | 1,504 |
| Runs with a premature accepted marker | 0 | 0 | 1,164 |
| Total writer stall clocks | 71,278 | 68,844 | Excluded |
| Total clocks through valid marker delivery | 228,773 | 227,511 | Excluded |

Commit delivered sooner in 167 pairs and tied in 2,665. The aggregate reduction was 0.55%. The large one-address example illustrates a mechanism, not typical speedup. The equal-word witness is separate from this grid. The Python oracle derives the last owner arithmetically from append count and address, checks all 18 columns across 668,131 clocks and compares accepted words with the original stream. [Additional tests](../tests/test_ring.py) include 11,664 short runs, column mutations and 40 projections into the retained reader at the observed append times.

## Interface and limits

Prefix each [reader line](TRACE_READER.md#interface-and-limits) with capacity (1–256) and policy (`pin`, `commit` or `early`). Use `reserve` for response slots. Record times are earliest write edges. Six columns follow the original twelve. They give the appended sequence, cumulative writes, sampled owner, sampled word, live alias flag and writer block reason (0 none, 1 full, 2 pinned). Absent IDs are −1 and absent data is zero.

This is synthetic software replay. A C-word ring budgets 32C data bits plus separate response storage and control state. The stimulus queue can wait indefinitely. Writer stalls in this replay do not feed back into matrix execution. The [coupled model](COUPLED.md) measures that effect. Same-edge read and write assume independent access with read-before-write behavior. Bus contention, finite sequence counters wrapping, HDL timing, area and physical throughput remain open.
