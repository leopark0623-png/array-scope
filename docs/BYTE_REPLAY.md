# Find the first stale byte

[ArrayScope](../README.md) · [Offline replay](../byte-replay.html) · [Independent checker](../tests/pin_reference.py) · [Fault experiment](../tests/replace_fault.py)

A reset cancels a partially written matrix. The next job can use different inputs, so reusing an old byte can change the signed result. This experiment locates the first bad destination even when the bus and multiplier traces agree.

## Run it

Extract the project ZIP. Open `byte-replay.html` locally. Select **51 · Half-word retained**, jump to **First difference**, then step back one clock. The first word of the new bank has no bytes yet. Step forward and compare the two low bytes.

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

In the second stimulus, two terms cancel in column zero. A reset at 51 reuses bytes that exactly match the new result. At 56 the cancelled bank also contains part of column one, revealing a difference at clock 112, address 4. The 12 matching cases require source tracking to distinguish the two generations. These counts describe this synthetic C++ fault and stimulus, with one reset and periodic masks. External RTL and hardware timing remain unverified.
