# Find the first stale byte

[ArrayScope](../README.md) · [Offline replay](../byte-replay.html) · [Independent checker](../tests/pin_reference.py) · [Fault experiment](../tests/replace_fault.py)

A reset cancels a partially written matrix. The next job can use different inputs, so reusing an old byte can change the signed result. This experiment locates the first bad destination even when the bus and multiplier traces agree.

![The source checker flags a cancelled pair at clock 106. Values first differ at clock 112.](../examples/source_window.svg)

## Run it

Extract the project ZIP. Open `byte-replay.html` locally. Select **51 · Half-word retained**, jump to **First wrong value**, then step back one clock. The first word of the new bank has no bytes yet. Step forward and compare the two low bytes.

From the project directory with Make, C++17, Python 3.9+ and Node.js 18+ run

```sh
make byte-replay-check
python3 -B examples/replace_pins.py
python3 -B tests/replace_fault.py --json > build/byte-runs.json
```

The check compiles a disposable faulty executable, compares all five embedded traces against fresh runs and tests navigation in Node. The production binary has no fault switch. The JSON command exports the replay data separately.

To inspect an individual run, use the [stream command](STREAM_PINS.md#replay-the-experiment) with `--reset-at 51 --pin-bus parallel --replace 1 --commit-ready 00100` in place of `--reset-at 46`. Append another complete matrix problem before the heredoc terminator. For the first replay, repeat the original problem and change the first entry of A from 0 to −128. The [example](../examples/replace_pins.py) automates both arbitration policies.

## Data completion and publication

[Two-channel mode](PIN_BUS.md) with replacement adds an explicit commit offer K. The mask repeats in absolute time. A blocked K leaves the complete bank pending. Reset wins even on an eligible commit edge. The two jobs may differ in shape. The selected cache, lane count, order and arbitration policy stay fixed.

| Requested reset | Effect in the first replay stimulus | Discarded bytes | Accepted K clock |
|---:|---|---:|---:|
| 51 | Cancel after one two-byte beat | 2 | 182 |
| 127 | Cancel a complete bank at its first eligible K | 36 | 257 |
| 128 | First result is already visible | 0 | 127 |

The K clock is zero-based. The sink boundary is one greater. With reset at 51, parallel and priority service finish the data transfers at different times. Both wait for the same commit slot. In the trace, the accepted K row shows the new visible generation and zero pending bytes.

## Localize the error

The temporary build remembers bytes actually written in generation zero, keyed by physical address. During replacement it selects a remembered value at every matching destination. The store audit samples the addressed byte after assignment. A tile can skip parts of a matrix row, so the first N accepted bytes need not occupy addresses zero through N−1.

At clock 100 the bus delivers `84 ff` at addresses 0 and 1. The faulty bank writes `04 00`. Both banks subsequently store `ff ff` at addresses 2 and 3. Interpreted as a signed little-endian word, `84 ff ff ff` gives −124 and `04 00 ff ff` gives −65,532. The first difference precedes publication by 82 clocks.

The Python reference schedules each job separately, rotates readiness masks at restart, and reconstructs every PE from input coordinates. It derives destination addresses from tile geometry and bytes from unbounded integer products. It checks the observed stores, publication, transaction counters and final matrix.

## What a value check cannot see

Each row below includes both arbitration policies and every requested reset from 0 through 128. All 516 comparisons preserved the bus, pin, timing and sink summary traces.

| Change to A, zero-based | Different stored value | Reused equal bytes | No cancelled output bytes |
|---|---:|---:|---:|
| A[0,0] = −128 | 156 | 0 | 102 |
| A[0,0] = A[0,2] = 1 | 144 | 12 | 102 |

In the second stimulus, two terms cancel in column zero. A reset at 51 reuses bytes that exactly match the new result. At 56 the cancelled bank also contains part of column one, revealing a difference at clock 112, address 4. The 12 matching cases require source tracking to distinguish the two generations.

## Source tracking

Select **56 · First difference at byte 4**. Choose **First stale source** to inspect clock 106, then **Visit original write** to see where the pair came from at 49. The old and new values both read `04 00`. Choose **First wrong value** to see `fe` replace `ff` at 112. The matching-prefix case at 51 has a source mismatch and no value mismatch.

In the pin build, the sink couples each byte to a simulation tag before selecting the data to write. When the disposable selector chooses an aborted byte, its original tag travels with it. The probe keeps the existing `stores` triples and emits one `store_sources` entry per byte in the same order.

| Field | Meaning |
|---|---|
| Generation | Job 0 before reset, job 1 after restart |
| Clock | Acceptance of the source beat, including any wait for readiness |
| Tile | Position in the scheduled output order |
| Offset | Byte within the tile, starting at zero |

The Python checker derives the expected tag from the independent service calendar. It compares tags before checking values. The earliest affected destination is reported with both tags. The test also reruns the value-only comparison. The controller does not consume these tags.

| Stimulus across both policies | Paired runs | Reused bytes in at least one write | Value alarm | Source alarm | Source alarm strictly earlier than a value alarm |
|---|---:|---:|---:|---:|---:|
| Changed first word | 258 | 156 | 156 | 156 | 0 |
| Matching prefix | 258 | 156 | 144 | 156 | 144 |
| Identical retry | 258 | 156 | 0 | 156 | 0 |
| Total | 774 | 468 | 300 | 468 | 144 |

Each pair uses a clean executable and the temporary fault. The clean runs raised zero source alarms. In the other 306 fault runs no old byte was selected. The 168 cases detected only by their source include all 156 identical retries with actual reuse. Two additional tests change the output width after cancellation at 65. They verify reuse at addresses 0–7 and 12–15 while skipping 8–11.

The report arrays in the JSON export contain counts in this order — value alarm, source-only alarm, no reuse, earlier source alarm among value alarms. Each replay's `reused` rows list destination clock and address followed by the four observed source fields. Regenerate the figure with `python3 -B examples/source_window.py > examples/source_window.svg` after updating the embedded traces.

These synthetic C++ comparisons exercise one selector fault, one reset request and periodic masks. They do not establish general fault coverage. An upstream error can arrive with a valid new sink tag. The six-clock lead describes detection in one trace. Physical cost, RTL timing and hardware throughput remain unverified.
