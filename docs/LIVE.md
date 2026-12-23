# How much of the return bus does the scheduler need?

The [interval scheduler](EPOCH.md) used to read a trace after a job. Its observation path now consumes **two data bits per clock** as the C++ stream runs. On the four-read experiment it recovers the same final set of possible latency patterns with tracing and issue auditing disabled. The callback adds no model clocks. Host runtime, hardware area and timing remain unmeasured.

## Try to send one bit

Download the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [Return bus lab](../live.html) locally. Select **Send VALID**. Both jobs use pattern 412 and show the same 15 VALID bits. At clock 19, A transfers slot 1 while B still holds it. A leaves 412 and 422 possible. B also admits 442, where a pause can hurt. With continuity guaranteed, only A qualifies for a pause on the next job.

Each button assigns a bit to one of five events. There are 32 fixed mappings. For every mapping, two equal-length jobs send identical bits yet require different pause decisions. Complementing every bit preserves a collision, so [16 witness pairs](../examples/live_width.csv) cover all 32. Even a decoder with the entire binary history cannot distinguish the two jobs.

This establishes a minimum of two data bits for **fixed, memoryless encoders of the current return event** that reproduce the specified decision. Clock, frame boundaries and reset are shared. A stateful transmitter, variable-length link or access to extra signals changes the problem. Always issuing immediately is possible with zero observations if the goal is only to avoid a slowdown.

## How the listener works

The [fixture](../tests/phase_fixture.hpp) uses one tag, two credits, no echo and greedy issue. Resets occur at clocks 0 and 4. A stale slot 0 reply transfers at 5. Beginning at clock 7, issue time selects one of three repeating flight times, each 1, 2 or 4 clocks. READY varies at clocks 8 through 31 and is high elsewhere. The useful result is a four-term signed INT8 dot product of −31,826.

| Return event | Code | Decoder action |
| --- | --- | --- |
| Idle | 00 | Eliminate candidates predicting an offer |
| Held, either slot | 11 | Eliminate candidates predicting no offer |
| Transfer slot 0 | 01 | Match slot 0 and mark its data present |
| Transfer slot 1 | 10 | Match slot 1 and mark its data present |

[Stream](../src/stream.hpp) calls the [listener](../src/return_monitor.hpp) once per committed clock. It sends no issue information, operand, latency label or future READY value. The caller owns the listener throughout the run.

1. [LivePhase](../src/live_phase.hpp) reconstructs the two-entry issue queue. Process the transfer, retire at most one ready head in order, then issue into the lowest eligible free slot. A transfer at clock t permits reuse from t + 4, so slot 0 first becomes available at 9.
2. The [filter](../src/phase_filter.hpp) keeps 27 candidates and predicts offers from issue times. A held offer retains its owner until transfer. Deferring the slot check can leave extra candidates during a stall. Only the **final** mask is guaranteed to match full observation.
3. The [driver](../tests/epoch.cpp) waits for successful frame completion before consuming the result. Missing or repeated clock numbers, unexpected resets, impossible transfers and a disappearing hold invalidate the capture. Discard an invalid frame. Start a fresh listener for each job. Issue immediately unless the [decision rule](FILTER.md) permits a useful pause and the pattern and alignment are known to persist.

## Why the bit assignment matters

In the first encoding, idle and held differed by one bit. A single substitution at clock 20 converted one valid frame into another with an opposite decision. The following inputs reproduce that pair.

| Pattern | READY from clock 8 | Clock 20 | Final candidates | Next issue |
| --- | --- | --- | --- | --- |
| 412 | 111101111001011111111111 | Held | 412, 422 | Pause |
| 442 | 111101111001111111111111 | Idle | 442 | Immediate |

Now only transfers have odd parity. Any one flipped data bit adds or removes exactly one transfer. A complete valid frame needs one stale transfer and four useful transfers. The [fault test](../tests/live.cpp) rejected all **11,926,852** single-bit substitutions, including flips in the prefix and final idle clocks. The receiver must consume the complete, externally framed job even if four useful transfers appear to have arrived early.

Both frames above last 24 clocks and now differ by **two** bits at clock 20. Changing 11 to 00 still escapes detection. The check provides no correction and assumes reliable clock, reset and framing. It gives no general guarantee for multiple errors or different job sizes.

## Reproduce the comparison

Use a C++17 compiler, Make, Python 3.10+ and Node.js for the viewer test. Run from the project directory.

```sh
make build/live build/epoch build/phase-filter
printf '414 1\n' | build/live
printf '412 111101111001011111111111\n442 111101111001111111111111\n' | build/live
python3 -B -m unittest discover -s tests -p test_live.py
python3 -B examples/live_study.py --check
python3 -B examples/live_study.py --faults
node tests/live.cjs
```

The first example prints `23 1048576 00000100000201000012000`. The fields are elapsed clocks, decimal candidate mask and one base-four digit per clock. Bit 20 selects pattern 414. A short READY prefix is padded with ones. The lab omits the common seven-clock prefix and two final idle clocks.

The [Python enumerator](../verify/live.py) branches on READY only when an offer is present. Idle clocks double the input weight without changing state. Any unused suffix contributes all its possible bit strings. A direct eight-bit enumeration checks that shortcut. Across 27 patterns the weights cover 452,984,832 pattern and READY combinations.

The [study](../examples/live_study.py) groups full issue and return histories independently to obtain the expected masks. For **185,170 representative runs**, it checks every compact symbol over **5,963,426 clocks** against C++. Each representative also runs with full trace and with observation off. All three modes agree on cycles and arithmetic. Both encodings distinguish 71,553 histories across phases and yield 73 final masks. These are synthetic simulation results. No RTL or physical bus was tested.

[Coverage by pattern](../examples/live_coverage.csv) · [Totals](../examples/live_totals.csv) · [Tests](../tests/test_live.py)
