# The right job can still supply the wrong read

[ArrayScope](../README.md) · [Step through the swap](../lane-watch.html) · [Reset interval check](INPUT_WATCH.md)

Two lanes can receive the right numbers from different requests in the same job. The reset interval check accepts both timestamps. Mode 2 checks which grant supplied each physical lane before the mesh consumes it.

## Reproduce

Run from the extracted project with a C++17 compiler, Make, Python 3.10+ and Node.js 18+.

```sh
make lane-watch-check
printf '3 3 3 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1\n' | build/flight \
  --resume 1 --trace 1 --order snake --size 3 --banks 2 --copy-width 2 \
  --bandwidth 2 --response elastic --response-ready 101 --reset-at 0 \
  --return-path tagged --latency 1 --check-inputs 2 --inspect 1 --tap 1
```

The single-job command retries the same matrices after reset. Expect seven advances, 18 valid inputs, six issue slots, no mismatch and nine outputs equal to 3. Omit both inspection flags to run the online check without retaining a mesh snapshot on each edge.

[The experiment](../examples/lane_watch.py) uses two copies of the same job in replacement mode, adding a final commit clock. It compiles a temporary faulty controller, checks the results against a separate Python reconstruction and compares the HTML data with fresh traces. Run `python3 -B examples/lane_watch.py --write` to refresh the embedded captures after a deliberate change.

## Follow one conflict

Start the offline demo with Elastic, 101 and Same bank. At the second diagonal A0 requests offset 1 and A1 requests offset 3. Both map to bank 1 under offset modulo 2. B has a separate pair of banks.

| Clock | Observed event | A0 and A1 after acceptance |
|---:|---|---|
| 12 | Grant A0 while the first diagonal advances | empty, empty |
| 13 | Response 12 is held | empty, empty |
| 14 | Accept 12 and grant A1 | 12, empty |
| 15 | Accept 14 and consume both lanes | 12, 14 expected |

The injected selector swaps the value and issue label of the two operands while leaving each destination's reduction index in place. The mesh sees 14, 12. The first witness names clock 15, lane 0, expected issue 12 and observed issue 14. Both values are 1. Neither the product nor the bus trace changes.

Switch to Separate banks. Adding floor(offset / 2) before taking the bank modulus maps offset 3 to bank 0. Both A lanes now issue at 12. B still splits across two rounds, so the advance stays at 15. The swapped A values and timestamps are identical. This is a blind spot even with a full timestamp.

## How the check works

[Stream](../src/stream.hpp) notifies [InputWatch](../src/input_watch.hpp) at each grant, live response acceptance and mesh advance. One signed 32-bit slot per lane holds −1 for empty, −(t+2) for an outstanding grant at t, or t after acceptance. The packet's issue clock must match the pending grant. A held response makes no change. Reset clears both pending and accepted state. An obsolete return never fills a lane. Sampling precedes elastic refill so a new grant can reuse the same lane on the same edge.

[Python](../verify/input_watch.py) builds the expected wavefront from the matrices. It validates port ordering and gathers accepted responses until the next advance. It checks every observed issue and the online summary, including the first mismatch. Both checks rely on the simulated grant interface and on labels following their data. Neither independently verifies physical wiring.

| Array side | Mode 1 issue table | Mode 2 slots | Mode 2 table payload |
|---:|---:|---:|---:|
| 3 | 0 | 6 | 24 bytes |
| 8 | 0 | 16 | 64 bytes |
| 16 | 0 | 32 | 128 bytes |

The table counts the additional 2d signed 32-bit entries only. It excludes vector metadata, witness fields, source matrices, token labels and trace buffers. These are software storage costs. No synthesis or hardware timing is implied.

## Evidence and limits

The sweep uses all-one square matrices of sides 2–5, both operand sides, two bank mappings, serial and elastic returns, three ready patterns and two latency sequences. Each of the 192 configurations runs clean and with the same swap under each check.

| Injected swap | Cases | Mode 1 alarms | Mode 2 alarms |
|---|---:|---:|---:|
| Different issue clocks | 96 | 0 | 96 |
| Same issue clock and value | 96 | 0 | 0 |

Every detected swap produces exactly two source errors on the first affected advance. All 192 clean runs pass. Four additional signed cases with unequal values trigger both data checks. [Direct tests](../tests/lane_watch.cpp) reject duplicate grants, early acceptance and incomplete deliveries. [Trace regressions](../tests/test_lane_watch.py) include reset on every edge of four schedules, multi-clock holds, clipped tiles, signed extremes and tampering.

Mode 2 inherits the single-credit, single scheduled reset, unstaged snake configuration. It checks origin at consumption, so it cannot prove the absence of an earlier timing fault. A same-clock swap of identical values needs an independent source-lane identity.
