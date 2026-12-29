# A missing grant with no late multiply

[ArrayScope](../README.md) · [Offline bank replay](../bank-watch.html) · [Monitor source](../src/advance_watch.hpp)

A single-entry response register can accept a new bank request on the same edge that the previous result leaves. A controller that misses this opportunity can still produce the right output at exactly the right time. What should a testbench observe?

## Run the experiment

From the extracted project, use Make, a C++17 compiler, Python 3.10+ and Node.js 18+.

```sh
make bank-watch-check
printf '1 2 1 1 1 2 3\n' | build/flight --resume 1 --trace 1 --order snake \
  --size 2 --banks 2 --bandwidth 2 --copy-width 2 --response elastic \
  --response-ready 01 --sum-guard 13 --check-advance 4
```

The second command runs the clean controller. Expect `c=[[5]]`, eight clocks and `advance_watch.first=null`. The Make target also builds a temporary variant that suppresses a single refill. Open `bank-watch.html` locally and switch the response mask from **01** to **1**. Select a larger job to inspect individual bank conflicts.

## Why a lost opportunity can be invisible

The row [1, 1] multiplies the column [2, 3]. Both operand banks grant lane 0 of their own side at clock 2. The first response is accepted at clock 3. Under mask 01, odd clocks permit acceptance. Clock numbering starts at zero.

| Clock | Clean controller | Faulty controller | Accumulator after edge |
|---:|---|---|---:|
| 2 | Issue first pair | Issue first pair | 0 |
| 3 | Accept first pair and issue second | Accept first pair only | 2 |
| 4 | Hold second response | Issue second pair | 2 |
| 5 | Accept second pair | Accept second pair | 5 |

The checker reports `{"cycle":3,"field":"grant","expected":5,"actual":0}`. Bit positions 0 and 2 encode A lane 0 and B lane 0 on a size-two array. The value 5 in this mask happens to equal the dot product. They represent different quantities.

| Response mask | Clean clocks | Faulty clocks | All recorded mesh samples identical |
|---|---:|---:|---|
| 1 | 7 | 8 | No |
| 01 | 8 | 8 | Yes |
| 001 | 11 | 11 | Yes |
| 101 | 8 | 8 | Yes |

An always-ready sink makes the lost cycle visible in this example. A stalled sink exercises the stability of a held reply. Both are useful tests.

## Coverage and checks

[The experiment](../examples/bank_watch.py) uses four masks and five workload/layout pairs. Alongside the dot product it uses seeded 4 × 5 × 4 and 5 × 3 × 6 jobs with A/B skews (0,0) and (1,2), four banks per operand and scheduled holds. For every clean simultaneous acceptance and issue, the temporary C++ build suppresses just that issue and resumes normally.

- All 20 clean controls agree with the unmodified build. All 220 single omissions are detected on their first missing grant.
- All 220 still return the correct matrix. In 137 cases the full list of mesh sample clocks, generations, tile indices, enable bits and packed sum signatures is unchanged.
- The [regression suite](../tests/test_bank_watch.py) exercises cancellation at every edge of two 116-clock runs, clipped tiles, the highest lane bit, 75 seeded layouts and malformed records. Separate C++ input tests inject an incorrect source clock, a missing lane, early acceptance and a missing advance.

Grouping the same 55 opportunities by response availability reveals how much a runtime-only test misses.

| Repeating mask | Unchanged sample lists | Extra clock distribution |
|---|---:|---|
| 1 | 0/55 | 55 runs cost one extra clock |
| 01 | 55/55 | All tied |
| 001 | 55/55 | All tied |
| 101 | 27/55 | 27 tied and 28 cost two extra clocks |

After an acceptance under 01 or 001, the next edge is always blocked. A delayed issue can still reach the next open slot. Under 101, two adjacent ones meet across the mask boundary. Missing that second slot can cost two clocks.

The monitor ranks each lane within its physical bank for one tile at a time. Requests of equal rank share a turn. A registered turn keeps its original issue clock until the response is accepted. Serial service waits until the next edge to issue again. Elastic service can refill immediately unless a scheduled hold or a diagonal without inputs intervenes. Reset cancels the pending local packet. The absolute ready-mask phase continues.

[The Python checker](../verify/bank_watch.py) builds per-bank queues from matrix coordinates, reserves service clocks with the existing [calendar](../verify/banking.py), and reconstructs external transfers from the serial tile order. It checks exact bank IDs, offsets, values, response payloads and every recorded signature against dot-product prefixes. It replays the entire suffix after the injected omission. The C++ monitor compares lane masks and timing, so a data-only error or duplicate lane can require the separate payload check.

## Limits

Mode 4 covers unstaged two-slot snake traversal with local bank service, either immediate or registered with one pending packet. It excludes split transfers, recycling, tagged links and variable return latency. Response masks and reset require registered mode. The experiment uses synthetic data. The counts describe this fault set only. Packed signatures can collide. The monitor uses simulation storage and does not estimate RTL area, frequency or power.
