# Size a trace FIFO for bursty service

[Change the service pattern offline](../capture.html) · [Inspect the example input](../examples/capture.txt) · [Read the C++ replay](../src/capture.cpp)

When a logger loses two records, the [single-loss decoder](LOST_ROW.md) is outside its guarantee. A wider capture buffer can help, but how many slots does it need? Here the source installs a record every seven clocks. The port can transfer 16 words per 28 clocks, exactly the average demand for four words per record. The order of those grants determines whether the queue overflows.

![Two slots with a 12-clock gap. The raw trace either loses two records or stalls twice for two clocks each. Both packed runs finish without stalls.](../examples/capture.svg)

## Reproduce

From the project directory, use a C++17 compiler, Make, Python 3.10+ and Node.js.

```sh
make capture-check
build/capture < examples/capture.txt
python3 -c "from verify.trace_depth import capacity; print(capacity(28,16,7,4), capacity(28,16,7,1))"
```

The replay reports 65 producer clocks and 67 clocks including drain. The capacity function returns (slots, witness length in records). The example gives (3, 1) and (2, 1). Extract the project ZIP and open `capture.html` to compare rates, shift the pattern or type your own 28 bits. The page checks each preset against [saved C++ results](../examples/capture-data.js). Custom patterns run locally in JavaScript.

## What advances on a stall?

[The experiment](../examples/capture_fifo.py) runs the existing C++ split-K model and checks it against the Python schedule, job plan and arithmetic reference. It extracts installed M, K, N and pass depth D at source edges 5, 12, 19, 26, 33, 40, 47 and 54. Records 1–7 are the diagnostic shapes. Record 8 is a 1×1 sentinel that publishes 72 on edge 60. The trace buffer survives the source resets.

The second C++ model replays those arrivals with a global clock enable. All source events, including memory responses and resets, pause together during a hold. The trace port observes its own advancing wall clock. This assumption allows replay of the same source trace. A live memory bus with independent deadlines would need a separate protocol model.

1. If ready and occupied, send one word from the old head. Only its final word releases the slot.
2. Admit a new record on the same edge if there is space. The first transfer of that record must wait at least one clock.
3. If full, **drop** discards the new record and advances the source. **Hold** keeps the installation pending and retries on the next wall edge.
4. After publication, continue draining until empty. The chart marks admission, drops and stalls above each occupancy bar.

Raw stores M, K, N and D in separate 32-bit words. Packed places the same values at bit offsets 0, 5, 18 and 23 with widths 5, 13, 5 and 8. Bit 31 stays clear. The input rejects illegal shapes before encoding. Packing preserves every legal value but cannot show faults in the discarded upper bits. No timestamps or IDs occupy the modeled FIFO. Event labels and the acceptance log are verification metadata.

## Why equal bandwidth can fail

With two slots at phase zero, repeat four grants and three denials four times for distributed service. For burst service use sixteen grants followed by twelve denials. Both masks have 16 ones.

| Service | Format and policy | Peak slots | Dropped records | Producer clocks | Including drain |
|---|---|---:|---|---:|---:|
| Distributed | Raw, hold or drop | 1 | None | 61 | 61 |
| Burst | Raw, drop | 2 | 4, 8 | 61 | 61 |
| Burst | Raw, hold | 2 | None | 65 | 67 |
| Burst | Packed, hold or drop | 2 | None | 61 | 61 |

The second raw record writes words on edges 13, 14 and 15. Its last word waits until edge 28. Record 3 takes the other slot at edge 19. The fourth arrival at 26 must wait or be lost. In hold mode, release and replacement both occur at 28. A second two-clock hold delays the sentinel. In drop mode, record 8 is absent from the log even though the computed product still publishes.

Across all 28 burst phases, raw with two slots loses records in 20 phases under drop. Phase 7 loses records 3 and 7, both diagnostic. Packing with two slots avoids all drops and stalls, though the last transfer can finish after publication.

## A bound for every placement of the grants

[The sizing function](../verify/trace_depth.py) assumes an initially empty FIFO, fixed arrival spacing S, W words per record and a repeating period P containing G grants. It finds the smallest depth that prevents both stalls and drops indefinitely for **every** ordering of those grants. If WP > GS, demand exceeds service and no finite depth suffices.

For a block of n consecutive records, the longest time to obtain nW grants after its first arrival is

```text
L(n) = nW + ceil(nW / G) × (P − G)
```

Each full period contributes exactly G grants. In the last partial period, all denials may come first. A repeated block of denials followed by grants attains the bound. Consider the last uninterrupted stretch of work ending with a given record. Its first record arrived (n−1)S clocks earlier, so the final record's residence is bounded by L(n) − (n−1)S. If the queue emptied earlier, start the block at the later arrival. Every possible block length is included.

A slot must be reusable by the arrival D records later. Simultaneous release and admission are legal. Thus the required depth is the maximum of ceil(L(n)/S) − (n−1). For necessity, start with all denials immediately after the first arrival. No schedule can finish n records before those nW transfers, even with an unlimited buffer. To evaluate the maximum, use n from 1 to G/gcd(G,W). Increasing n by that range adds a whole number of service periods, and the residence bound cannot increase under stable load.

For P=28, G=16 and S=7, the first record can wait twelve clocks before service. The worst residence is 16 clocks raw and 13 packed. This requires three raw slots or two packed slots. The modeled data storage falls from **384 to 64 bits** at these respective depths. These counts exclude control, encoding and physical memory granularity. They are not synthesis results.

## Independent checks and limits

- [The Python oracle](../verify/capture_fifo.py) schedules transfers by grant rank and prior completion times. It checks every transfer edge, payload, admission, peak occupancy and completion time without simulating a ring pointer.
- [Short-trace tests](../tests/test_capture.py) cover 24,192 combinations of five-edge arrival subsets, live six-edge masks, policies, formats and depths. Corruptions, illegal input, a 256-edge gap between grants and same-edge replacement have explicit checks.
- [Sizing tests](../tests/test_trace_depth.py) compare the formula with C++ high-water marks in 2,291 stable short-period runs across 296 parameter groups. A 1,024-record burst replay checks the required depth and one slot less. The 30,421,755 possible 16-of-28 masks are covered by the argument above, not individually simulated.
- The seven-shape scan runs 672 preset configurations including phase rotations. The diagnostic check uses the verification log to exclude the terminal marker. A deployed logger would need framing or an independently known end condition.

### Replay interface

Each input line contains source clock count (1–65,536), FIFO slots (1–64), format (`raw` or `packed`), policy (`drop` or `hold`), repeating ready bits (1–256 bits including a grant), record count (0–1,024), then one group of five integers per record (zero-based source edge, M, K, N, D). Edges must increase strictly and precede the source clock count. Output JSON lists producer and total clock counts, peak slots, [wall edge, accepted flag] per arrival and [wall edge, word] per transfer. Malformed lines stop the replay with exit 2.
