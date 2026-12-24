# When is a free queue entry usable?

[ArrayScope](../README.md) · [Offline trace viewer](../elastic.html#credits) · [Results and replay inputs](../examples/return_credits.json) · [Capacity controls](CAPACITY.md)

A memory queue can have an empty entry while its issuer still sees a full queue. Registering a return signal delays the news by one clock. At depth one the effect accumulates across a matrix product. With two entries the issuer can often spend a different credit while the first one is travelling back.

![Registered feedback adds 12,382 simulated clocks at depth one and 316 at depth two](../examples/return_credits.svg)

## Matched experiment

Each row compares the same 768 synthetic inputs with immediate and registered feedback, in that order. The final three columns count how often the registered path publishes earlier, at the same time or later. Clocks are sums. The port can still owe responses or credits after publication.

| Read entries | Result clocks | Clocks to idle | Earlier | Tie | Later |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 73,612 → 85,994 | 74,452 → 86,722 | 0 | 60 | 708 |
| 2 | 66,142 → 66,458 | 66,365 → 66,681 | 2 | 609 | 157 |
| 3 | 65,317 → 65,342 | 65,616 → 65,641 | 0 | 749 | 19 |
| 4 | 65,232 → 65,232 | 65,531 → 65,531 | 0 | 768 | 0 |
| 1 + stage | 71,398 → 82,076 | 72,250 → 82,814 | 0 | 32 | 736 |
| 2 + stage | 66,092 → 66,321 | 66,315 → 66,544 | 2 | 605 | 161 |
| 3 + stage | 65,306 → 65,338 | 65,605 → 65,637 | 0 | 745 | 23 |

The [grid](../examples/capacity.py) crosses two shapes (1×2×1 and 3×8×3), four link schedules, widths of 1–4 bytes, three READY patterns, four reset pairs and two parity transports. Each job's first read takes 17 clocks. The lending policy and fixed tag priority stay constant. Each extra stage holds one response. Three additional controls charge that stage against the existing depth. In all 4,608 direct/capped pairs, raw receiver pins and normalized events including credit balances match. The comparison removes only the private handoff and queue occupancy on byte beats.

**Timing tradeoff.** For a sequential batch with no inter-job drain cost, the registered design needs a frequency ratio of 85,994 / 73,612 (about 1.1682) to break even at depth one. At depth two the threshold is about 1.0048. If jobs must drain first, use the idle column instead. These are requirements inferred from simulated cycles. The model supplies neither a physical frequency nor an area estimate. A single-bit return register suffices at one release per clock and a free counter needs enough states for 0 through depth. The two receiver slots, packet storage and ID timers remain separate costs.

## Replay four cases

Extract the project ZIP, open `elastic.html#credits` locally and use the clock buttons. The replay panel gives both commands and the signed product. Clock indices start at zero.

- **One slot** shows a 138 → 200 result. At edge 26 the cancelled packet drains. The delayed path waits until 27 to issue, then encounters READY low at 45. A one-clock delay changes the phase of later transfers.
- **Later wins** shows a 126 → 124 reversal. At 25 a cancelled original stalls and enters the stage. Immediate issue selects tag 1, slot 0, sequence 0. At 26 the old packet drains, letting registered issue use tag 0, slot 0, sequence 1 instead. At 77 only the registered path can issue. The other is waiting for ID reuse.
- **Reset in flight** is a directed test. At 7 admission releases the queue entry. At 8 its credit arrives during reset. At 10 the receiver drops the cancelled original. Returning another credit here would double-count the entry.
- **Final credit** uses a clock-based delay outside the grid. Both jobs publish −25,184 after 19 clocks. Two stale packets drain at 69 and 70. Edge 70 both receives a credit and launches the next one. Idle takes 71 clocks with immediate feedback and 72 with registered feedback.

## Trace contract

Append `_fb0` or `_fb1` to a shaped rolling or lending policy after any `_buf`, `_cap` and `_rr` suffixes. Omitting feedback preserves the original interface. For example, run the registered side of **Final credit** with a C++17 compiler and Make.

```sh
make build/watch
echo '2 60 1 6 11 pool double 20 1 11 1 lend_fb1 1 2 extra 9 mesh shift 0 oldest 4 2 shape 1 2 1 0' | build/watch --sideband
```

The line `balance used free returning arrived` precedes each tick, reset or tail marker. Sample after service and reservation. The invariant is **used + free + returning = depth**. Arrived counts this edge's visible returns, which can already have funded a reservation. A reset suspends receiver handshakes while the memory link and credit channel advance.

A direct or capped path releases on an original take or drop. An uncapped stage releases on admission, even under backpressure. Copies never return issue credits. A queue wait means the issuer lacks a visible memory credit. A credit wait refers to the independent receiver slots. Several constraints can overlap. For example, at depth four the queue wait count rises from 67 to 91 yet every publication time ties. A wait counter alone cannot establish lost cycles.

## Reproduce and challenge the checks

Run `make test` and `make return-credits` with Python 3.10+ and Node.js 18+. To regenerate the study and viewer data, run `python3 examples/return_credits.py` then `python3 examples/return_view.py`.

The [C++ channel](../src/stream.hpp) counts credits. The [Python calendar](../verify/watch.py) infers service from changes in occupancy before issuing. A separate [handshake checker](../verify/return_credits.py) reconstructs ownership and expected arrival time from packet IDs. The [pin audit](../verify/source_bytes.py) compares signed lanes against source operands and rebuilds the product. [Negative tests](../tests/test_return_credits.py) change the timing while keeping the total constant, duplicate releases, remove samples, spend an invisible credit and truncate the final return.

Across 15,360 simulations and 1,401,181 edges, the registered half saw 148,536 releases and as many arrivals, including 444 on reset. It had 44,296 simultaneous releases and reservations and 13,926 overlapping arrivals and releases. The two directed reset and tail examples are outside these totals. The finite grid uses one return path with no independent return stalls. These results describe a software model. RTL timing and physical implementation remain open.
