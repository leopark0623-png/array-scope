# What needs to survive a trace trigger?

[ArrayScope](../README.md) · [Offline inspector](../sink-trigger.html) · [Raw probe experiment](SINK_PROBES.md)

A byte can be wrong while the receiver is stalled and recover before the handshake. Compare every edge and freeze a short history on the first difference. Can the record still show the reset that preceded it?

![Five rolling slots keep the reset in 128 of 192 differing runs. Four rolling slots and one reset slot keep it in all 192.](../examples/sink_trigger.svg)

## Reproduce

From the extracted project root, use Make, a C++17 compiler, Python 3.10+ and Node.js 18+. The fault builds use temporary source copies.

```sh
make sink-trigger-check
python3 -B examples/sink_trigger.py --case base carry 12 --depth 4
python3 -B examples/sink_trigger.py --case base mux 13 --depth 4
python3 -B examples/sink_probes.py --case base mux 13
```

The first case resets at clock 12. The next byte appears at 26. The original model offers byte 0 (0x21), while the faulty model offers byte 1 (0x00). The four rolling records cover 23–26. A separate slot holds 12. Clocks 13–22 are lost. In the second case the held byte at clock 13 changes from 0x84 to 0x21. Four bits differ, so parity agrees. Both models transfer 0x84 at 14. The last command prints both complete streams.

## Predict before comparing

1. The [Python driver](../examples/sink_trigger.py) reconstructs the descriptor fields from the input matrices and split depths. It packs each word in little-endian byte order. The [issue planner](../verify/issue_plan.py) starts with installation dates from the Python split-K reference, applies reset retention, then exposes the current word and byte **before** advancing on ready.
2. The [port reference](../verify/two_clients.py) schedules the two clients. Only predicted replies return to the planner. Observed bytes, requests, grants and completion time never steer the prediction. The driver checks the unmodified C++ model against this stream and checks each temporary model against the same prediction.
3. The [C++ trigger](../src/sink_trigger.cpp) compares 13 wires per edge. It freezes the rolling window and latest reset together, including a reset on the trigger edge. A parallel comparison tracks the first mismatch in five control wires or one data parity bit through the whole frame. A batch oracle checks each result by slicing complete rows. The existing reassembler also checks the faulty stream against its local port observations.

## Results and cost

Two workloads, three mutations and all 92 single-reset positions give 552 paired runs. All 552 clean streams match. Of the faulty runs, 360 are indistinguishable at the sink. Each mutation produces 64 visible mismatches. The full comparator flags all 192 differing streams. Parity with controls flags 171, missing 21 mux cases. These are synthetic fault injections.

| Inclusive clocks from reset to first difference | 1 | 11 | 12 | 13 | 14 | 15 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Runs | 128 | 14 | 16 | 16 | 16 | 2 |

A continuous window of 14 records loses two resets. Fifteen is sufficient here. Reserving a reset slot sacrifices one recent sample when the reset already lies in the window. Even two slots can retain both endpoints in this sweep. Five leave room for three clocks of context before the trigger. With repeated resets the latest one may be unrelated to the cause.

The comparison counts retained records. Each contains a clock number, reset, prediction and observation. The CLI always computes a reset slot alongside the ring. For the rolling-only policy we score only the ring. The streaming comparator uses O(depth) history and O(1) work per clock before reporting. The Python test harness buffers complete runs. Predictor state, data wires, counters, control logic and compiler padding are outside the record count. No area, timing or hardware measurements are inferred.

## Feed the checker directly

```sh
printf '2 1\n0 1 0 0\n1 0 2692 2593\n' | build/sink-trigger
```

Use unsigned decimal fields and one line per record (127 characters maximum). The header gives frame length (1–100000) and rolling depth (1–64). Rows give consecutive clock from zero, reset (0 or 1), predicted sample and observed sample (0–8191). Bits 0–7 carry data, 8–9 byte index, 10 last, 11 valid and 12 fire. Nominal idle is zero. Raw control faults remain representable.

JSON fields `first` and `parity` use −1 for no alarm. `window` ends at the first full mismatch and `anchor` is the latest reset row through that edge. A match returns an empty window and null anchor. The executable consumes the frame through EOF before reporting, returning status 2 without a report for malformed input, including a bad suffix after a mismatch.

[Tests](../tests/test_sink_trigger.py) include individual wire flips, late parity alarms, a 100000-row wrap, 12 repeated-reset configurations and 72 shared-port stress configurations. The [viewer test](../tests/sink_trigger.cjs) compares each trigger with the raw probe data and checks both policies at every displayed depth. The software prediction assumes an eager byte sink, a known schedule and trusted reset input. It cannot localize all upstream faults.
