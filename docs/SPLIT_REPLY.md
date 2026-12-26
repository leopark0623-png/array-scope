# Which replies need data storage?

A write acknowledgement needs to identify a completed store. A read returns partial sums. If every write consumes a read credit, the controller can stall even when the read queue is empty. Splitting admission helps some workloads but cannot remove contention at a shared retirement port.

[Open the offline viewer](../trace-reader.html#split-reply) after extracting the project. Select **Writes ahead of a read** and move the clock slider from 85 to 98. Read 8 is present at 85. Two older write acknowledgements retire at 87 and 88. The next grant comes at 98. The read waits 13 clocks, including two missed opportunities because the head of the queue was a write.

![A cancelled read and a live read wait together at clock 98](../examples/split_reply.svg)

In the default example a reset at 35 cancels read 4. A newer read at the same address returns first, at 81. The old read still owns its reservation. At 97 it arrives with the pair `[53, 5]`. At 98 live read 10 arrives, bringing the queue to two. At 99 the old reply drains without changing the new result. Read 10 retires at 100.

## Reproduce

Use a C++17 compiler, Make, Python 3.10+ and Node.js. Run `make split-reply-check` in the project directory. This builds the coupled executable, exercises the [directed cases](../tests/test_split_reply.py), recomputes the [comparison](../examples/split_reply.py) and checks 62 slider positions against the bundled data.

```sh
python3 -B - <<'PY'
from examples.split_reply import replay, collisions
jobs = replay(35, '10000000001', 1)
print([j['publication_clocks'] for j in jobs])
print(collisions(jobs[2]))
print(jobs[2]['reply_state'][85], jobs[2]['c'])
PY
```

Expected publication clocks are `[127, 113, 113, 113]` in table order. The blocking grants are `[87, 88]`. State at 85 is `[2, 1, 8]`. Every result is `[-96, 39, -54, -14, -54, 39, -96, 35]`.

## What changed

Use the [coupled interface](COUPLED.md#clock-contract-and-checks) and append `--reserve split --return-buffer N --observe-data` for 1–32 read reservations. The existing [strict policy](SPILL_CREDITS.md) charges every external request. Both policies check pre-edge ownership and retain the physical slot until retirement. Reset cancels the consumer and preserves outstanding reservations.

- The [C++ model](../src/posted.hpp) marks each returned store in its request entry. A FIFO of returned read IDs points to pairs in the same request table. No second copy of the payload is needed. A full physical table or address fence still blocks issue. Hold reason 4 now applies only to reads in split mode.
- The one arrival lane orders by due clock and then request ID. Only one response can retire per grant, still in arrival order. A read cannot bypass an earlier acknowledgement. A same-edge arrival and retirement leaves no queued entry.
- JSON `reply_state` records waiting ACK count, waiting read count and first read ID (−1 when empty) after each elapsed edge through publication. `backlog` remains their sum and can exceed N. The [independent checker](../verify/split_reply.py) reconstructs ownership from accepted commands and rebuilds the waiting set from arrival and retirement edges. The Python calendar also predicts issue stalls, numerical results and local retirement times.

## Matched experiment

Each run multiplies signed 2 × 4 and 4 × 4 matrices in two slices. Reset replaces the left operand with its negative. The four request slots consume 32 bytes and the panels consume 12. All policies have the same **44-byte payload budget**. Every setting combines a reset at 35, 36, 40 or 44 with five grant masks, five replacement read delays and three trace latencies. The first job has a 64-clock read delay. Writes take one clock to become due. Delays follow the job and operation type, so suppressing a request does not rotate later delays.

| Policy | Reservation limit | Sum of publication clocks over 300 settings |
|---|---|---:|
| Shared 1 | One request | 53,833 |
| Split 1 | One read | 51,898 |
| Split 2 | Two reads | 48,631 |
| Shared 4 | Four requests | 48,631 |

Split 1 beat Shared 1 in 198 settings, tied in 22 and lost in 80. Faster issue can expose a read to reset, leaving a cancelled read in possession of the only credit. In the default example Shared 1 takes 119 clocks and Split 1 takes 147. Split 2 tied Split 1 in 130 settings and finished earlier in 170. Two reads waited together in 10 settings. In 14 settings, older ACKs took 23 grants while a read was waiting.

**Why two works here.** A job blocks on its first unresolved read. With one reset, at most one cancelled read and one live read can coexist. Split 2 and Shared 4 matched on every common output field, including the entire event stream. A [two-reset test](../tests/test_split_reply.py) breaks this equivalence. Resets at 35 and 62 leave two old reads pending. The next read issues at 98 with two credits and at 88 with three, changing publication from 142 to 132 clocks.

## Limits

The model already keeps one arrival flag per request slot. The split policy still needs those flags and adds queue bookkeeping. With four stable physical slots a two-entry FIFO could use four index bits, a one-bit head and a two-bit count, excluding routing, ID mapping and control. The simulator uses full IDs for diagnostics. This is a payload comparison only. It establishes no SRAM, area or frequency saving. The runs use synthetic service schedules and do not verify RTL, hardware throughput or progress under indefinite starvation.
