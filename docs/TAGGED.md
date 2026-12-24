# When a second request slows recovery

[ArrayScope](../README.md) · [Offline comparison](../tagged.html) · [Single-slot protocol](FETCH.md)

A matrix job needs two eight-byte reads before it can run. A second request slot lets the reads overlap. It also lets the first job put an extra request in flight just before a reset. The replacement job must share the return port with that cancelled work.

![Recovery clocks for one and two slots at eight return periods](../examples/tagged.svg)

## Reproduce the reversal

From the project root, use a C++17 compiler, Make, Python 3 and Node.js 18 or newer.

```sh
make tagged-check
python3 -B examples/tagged.py --sweep
echo '1 2 2 1 20 1 1 1 2 1 2 3 5 6 7 8 1 1 1 1 -128 127' | build/split-k --posted address 2 6,1 00000001 --reshape overlap 1 --descriptor --tags 2 4 4
```

The last command replays the rightmost green bar. Change the tag count to 1 for the blue bar. Replace the grant mask with `1` to reproduce the leftmost pair. Open `tagged.html` locally and select **Sparse grants**, **Every clock** or **Reordered replies** to inspect accepted transfers. The page contains 144 checked pairs. It needs no server. Use `python3 -B examples/tagged.py --refresh` to regenerate its data and the chart after reviewing a model change.

Clock 2 interrupts the multiplication of [2, 3] by [[5, 6], [7, 8]] before any matrix traffic. The new job multiplies −128 by 127. Both paths publish −16,256. Recovery counts clocks strictly after reset X through publication V. Both reads have four clocks of latency. Only the final edge of each period grants a return. All other interfaces are ready throughout.

| Period | Tags | Cancelled returns | New requests | New returns | Activate | V | V − X |
|---:|---:|:---|:---|:---|---:|---:|---:|
| 1 | 1 | 4 | 5, 10 | 9, 14 | 15 | 21 | 19 |
| 1 | 2 | 4, 5 | 5, 6 | 9, 10 | 11 | 17 | 15 |
| 8 | 1 | 7 | 8, 16 | 15, 23 | 24 | 30 | 28 |
| 8 | 2 | 7, 15 | 8, 16 | 23, 31 | 32 | 38 | 36 |

At period 8 the extra old reply takes clock 15. Both controllers issue their new reads at the same clocks, yet both useful returns move back by a full period. The two-tag path requests 32 bytes in total versus 24 bytes. Its reserved response payload grows from 8 to 16 bytes outside matrix scratch. This accounting excludes the common shadow record, routing, timing and ownership metadata.

## Request and return rules

Append `--descriptor --tags COUNT FIRST SECOND` to a posted reshape command. Choose one or two slots and integer delays from 1 through 64. The older `--fetch` option remains separate. FIRST applies to byte offset 0 (M, K), SECOND to offset 8 (N, depth). Each request becomes eligible at its issue clock plus its delay.

* Offer the lowest free tag at the start of the clock. Hold that offer until a read grant or reset. An accepted request owns its tag through the response edge. A different tag can issue on that edge.
* A due posted spill has priority on the shared return port. Among eligible descriptor replies choose earliest due, then earliest issued. At most one reply transfers per grant. A fast second beat can arrive first.
* X cancels the offer and shadow fields. It preserves accepted requests across any number of sampled resets. A free tag can start replacement work while an old tag waits. Only current replies update the shadow, by offset. Discard old replies on transfer.
* Both current beats and every cancelled reply must clear before atomic activation I. This barrier keeps late descriptor replies out of the new panel window. The existing drain policy also waits for old spills before fetching.

Each setup clock records `[G, generation, request_offset, request_tag, issue, reply_tag, accept, reply_generation, reply_offset, x, y]`. A missing tag, offset or reply generation is −1. Absent payload fields are zero. An offered tag with a zero handshake bit is stalled. The peak counts occupied slots **after** each edge, so simultaneous release and allocation can use two distinct tags while the peak stays at one.

## Checks and limits

The [C++ controller](../src/tagged_fetch.hpp) advances by clock. The [Python reference](../verify/tagged.py) schedules whole transactions against reserved spill dates and cuts the schedule at each reset. A [separate checker](../verify/descriptor.py) reconstructs ownership and field values. [Tests](../tests/test_tagged.py) corrupt a stalled offer, reuse a retiring tag, alter reply data and exercise 256 consecutive resets.

The [recovery budget](../verify/restart_bound.py) uses only pre-restart history for outstanding state. The coarse budget adds C × max(F, S) + F + S + (C + 2) × (g − 1) clocks to existing setup and traffic costs. This serializes up to C cancelled waits and two new waits at delays F and S, with at most g − 1 extra clocks to the next enabled return edge per reply. Spill service is budgeted separately. The phase-aware version tracks outstanding due dates and reserves spill grants during overlap when no residual panel remains. It can overestimate recovery.

The sweep pairs all grant phases at periods 1–32, resets at 1 or 2 and delays (4, 4) or (8, 1). Two tags finish sooner in 86 pairs, tie in 1,136 and finish later in 890. The range runs from 8 clocks saved to 32 lost. Longer periods contribute more phases. These counts describe this grid, not a workload probability.

```sh
python3 -B examples/deadline.py --sweep --descriptor --tags 2 4 1
python3 -B examples/reshape_stress.py --seed 115 --descriptor --tags 2 9 2
python3 -B examples/reshape_stress.py --seed 116 --descriptor --tags 1 9 2
python3 -B examples/reshape_stress.py --seed 117 --descriptor --tags 2 1 64
python3 -B examples/reshape_stress.py --seed 118 --descriptor --tags 2 1 1
```

The separate deadline sweep covered 7,776 cases. The four stress runs covered 8,192 jobs and 5,885,430 clocks with no observed budget underestimate. The inputs and periodic service are synthetic. These results cover software simulation only. Hardware area, clock frequency and RTL equivalence remain unverified.
