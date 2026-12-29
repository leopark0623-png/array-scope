# The right job can still supply the wrong read

[ArrayScope](../README.md) · [Step through the swap](../lane-watch.html) · [Reset interval check](INPUT_WATCH.md)

Two lanes can receive the right numbers from different requests in the same job. The reset interval check accepts both timestamps. Mode 2 checks the grant clock for each physical lane. Mode 3 also follows the lane number assigned at that grant. This matters when two lanes issue together.

## Reproduce

Run from the extracted project with a C++17 compiler, Make, Python 3.10+ and Node.js 18+.

```sh
make lane-watch-check
printf '3 3 3 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1\n' | build/flight \
  --resume 1 --trace 1 --order snake --size 3 --banks 2 --copy-width 2 \
  --bandwidth 2 --response elastic --response-ready 101 --reset-at 0 \
  --return-path tagged --latency 1 --check-inputs 3 --inspect 1 --tap 1
```

The single-job command retries the same matrices after reset. Expect seven advances, 18 valid inputs, six issue slots, no mismatch and nine outputs equal to 3. Use `--check-inputs 2` to compare timestamps alone. Omit both inspection flags to run the online check without retaining a mesh snapshot on each edge.

[The experiment](../examples/lane_watch.py) uses two copies of the same job in replacement mode, adding a final commit clock. It compiles a temporary faulty controller, checks the results against a separate Python reconstruction and compares the HTML data with fresh traces. Run `python3 -B examples/lane_watch.py --write` to refresh the embedded captures after a deliberate change.

## Follow one conflict

Start the offline demo with Elastic, 101 and Same bank. At the second diagonal A0 requests offset 1 and A1 requests offset 3. Both map to bank 1 under offset modulo 2. B has a separate pair of banks.

| Clock | Observed event | A0 and A1 after acceptance |
|---:|---|---|
| 12 | Grant A0 while the first diagonal advances | empty, empty |
| 13 | Response 12 is held | empty, empty |
| 14 | Accept 12 and grant A1 | 12, empty |
| 15 | Accept 14 and consume both lanes | 12, 14 expected |

The injected selector swaps the value and attached labels of the two operands while leaving each destination's reduction index in place. The mesh sees 14, 12. The first witness names clock 15, lane 0, expected issue 12 and observed issue 14. Both values are 1. Neither the product nor the bus trace changes.

Switch to Separate banks. Adding floor(offset / 2) before taking the bank modulus maps offset 3 to bank 0. Both A lanes now issue at 12. B still splits across two rounds, so the advance stays at 15. The swapped A values and timestamps are identical. Mode 2 passes. Mode 3 records `lane=0` and `source_lane=1` with `expected_issue=issued=12`. The second mismatched lane brings `lane_errors` and `bad_lanes` to 2, with zero `source_errors` and `data_errors`.

## How the check works

[Stream](../src/stream.hpp) notifies [InputWatch](../src/input_watch.hpp) at each grant, live response acceptance and mesh advance. One signed 32-bit slot per lane holds −1 for empty, −(t+2) for an outstanding grant at t, or t after acceptance. The packet's issue clock must match the pending grant. A held response makes no change. Reset clears both pending and accepted state. An obsolete return never fills a lane. Sampling precedes elastic refill so a new grant can reuse the same lane on the same edge.

[Python](../verify/input_watch.py) builds the expected wavefront from the matrices. It validates port ordering and gathers accepted responses until the next advance. It checks every observed issue and the online summary, including the first mismatch. Both checks rely on the simulated grant interface and on labels following their data. Neither independently verifies physical wiring.

Mode 3 stamps the token at grant, before it enters the return path. Physical lanes are numbered 0 through d−1 for A and d through 2d−1 for B. A tap exports `source_lanes` with −1 on inactive pins and holds. On each advance the checker compares the label with the destination. It counts bad lane samples once even when several checks fail together. The first witness includes the observed source. Python reconstructs the expected lane set from accepted responses and the job, then checks all three counters and the first witness.

| Array side | Mode 1 issue table | Modes 2 and 3 slots | Table payload | ID bits per valid operand |
|---:|---:|---:|---:|---:|
| 3 | 0 | 6 | 24 bytes | 3 |
| 8 | 0 | 16 | 64 bytes | 4 |
| 16 | 0 | 32 | 128 bytes | 5 |

The table counts only 2d signed 32-bit slots. An encoded lane ID needs ceil(log₂(2d)) bits with a separate valid signal. The C++ flight build uses a 32-bit field per token in every mode, with −1 for absence. Only mode 3 populates that field. The table excludes vector metadata, witnesses, matrices and trace buffers. These are storage estimates and software field widths. No hardware area or timing has been measured.

## Evidence and limits

The sweep covers square sides 2–5, both operand sides, two bank mappings, serial and elastic returns, three ready patterns and two latency sequences. Each row below counts runs that raised an alarm. Both modes check the reduction index and value in addition to their labels.

| All-one matrices, bytes and labels move | Runs | Mode 1 | Mode 2 | Mode 3 |
|---|---:|---:|---:|---:|
| Different issue clocks | 96 | 0 | 96 | 96 |
| Same issue clock | 96 | 0 | 0 | 96 |

Clean mode 2 and 3 controls pass on all 192 schedules. Every detected swap affects two lanes at the first bad advance. Four signed controls with distinct values also exercise overlapping errors. [Direct tests](../tests/lane_watch.cpp) cover opposite ports with the same local index and reject duplicate grants, early acceptance and incomplete deliveries. [Trace regressions](../tests/test_lane_watch.py) cover reset on every edge of four schedules, held responses, clipped tiles, signed extremes and tampered captures.

### What if the labels stay on the right pins?

Select **Bytes only**. When both bytes are 1, the full JSON is identical to the clean run in all 192 cases. No downstream check of these signals can distinguish the two executions.

Select **Bytes only · probe**. With zero-based indices, set A[i,q] = i+1 and B[q,j] = j+1. The clean output is d(i+1)(j+1). At the second advance, swapping A0 and A1 adds j+1 to the first output row and subtracts it from the second. Swapping B0 and B1 changes the first two columns by ±(i+1). The demo shows C[0,0] moving from 3 to 4. All 192 repeated byte swaps now trigger the value check, with zero label errors. The test verifies the entire faulty matrix and checks that issue and advance clocks stay fixed.

This probe needs a reproducible fault. Equal bytes on different ports or a transient that disappears on replay may escape it. The injection targets the first two active inputs of one side on the second diagonal. The monitor requires a single credit, one scheduled reset and unstaged snake order. Checking origin at consumption cannot rule out an earlier timing fault or prove correct physical routing.
