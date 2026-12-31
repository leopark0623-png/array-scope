# A blocked read and a hidden reset fault

[ArrayScope](../README.md) · [Interactive replay](../stream-pins.html) · [Example](../examples/stream_pins.py) · [Independent checks](../tests/test_stream_pins.py)

A ready/valid memory port can wait while the mesh continues to multiply. A final matrix can also be correct while the multiplier input registers violate a reset requirement. This experiment checks both claims on the same nine-output signed product.

## Replay the experiment

Use Make, a C++17 compiler, Python 3.9+ and Node.js 18+ from the project directory. Open the HTML locally to inspect the recorded traces. The tests rebuild the example and a temporary faulty binary.

```sh
make stream-pins-check
python3 -B examples/stream_pins.py
python3 -B examples/stream_pins.py --json > build/pin-runs.json
python3 -B tests/stream_reset_fault.py --json > build/pin-fault.json
```

To inspect the reset run directly, use the following input. Each matrix uses row-major signed bytes. The first line is M, K, N.

```sh
build/stream-pins --resume 1 --trace 1 --stream-pins carry --inspect 1 --tap 1 \
  --size 2 --cache 2 --order snake --bandwidth 2 --stage 16 --stalls 1 \
  --read-ready 0001 --write-ready 010 --reset-at 46 <<'MATRIX'
3 5 3
0 1 0 -1 2
-128 0 127 3 0
0 -1 1 2 -2
1 0 -128
2 0 127
-1 1 -1
0 0 0
1 -1 1
MATRIX
```

Remove `--reset-at 46` for the original run. Change `--stage 16` to `--stage 0` to disable lookahead. The selected readiness patterns repeat in absolute time. The stage holds up to 16 input bytes. The shared port can transfer two bytes per clock.

## Which resource is blocked?

| Synthetic run | Total clocks | Blocked bus clocks | Mesh advances during blockage | Enabled PE additions during blockage |
|---|---:|---:|---:|---:|
| No staging | 155 | 88 | 0 | 0 |
| 16-byte stage | 137 | 91 | 14 | 12 |
| 16-byte stage, reset at 46 | 185 | 127 | 18 | 17 |

A blocked clock has a valid offer without acceptance. One advance can consume zero or several nonzero terms across the four processing elements (PEs). On the staged run the port spends three more clocks blocked, yet the product finishes 18 clocks earlier. Some of the waiting overlaps useful work. The change in total time also depends on where reads and writes land in the readiness patterns.

Follow the first early read for tile 1. The B payload `807f` stays stable from clock 40 through acceptance at 43. At 41 the mesh advances tile 0 and PE (0,0) adds 1 × 2. At 42 that same cell holds its sum at 2, with addition disabled. At 43 the mesh consumes a zero term and increments its count. The port and mesh each have a separate progress condition.

## What a final-output test misses

[Hold](OPERAND_ISOLATION.md) keeps the last useful pair and disables accumulation for a zero term. At a new tile, `--stream-pins clear` clears the whole PE and `--stream-pins carry` preserves only those two bytes. Both initialize the new tile after the demand loads, immediately before the first advance. During a load the preceding tile's registers can still be visible. A reset must cancel the pending offer and clear every cell on that clock. The following clock starts a fresh generation.

The [fault experiment](../tests/stream_reset_fault.py) changes one call in a temporary source copy. It uses the soft tile transition on hard reset, leaving input data behind. The checked-in simulator uses the hard clear. The experiment selects every blocked clock in the 137-clock reference run and restarts a separate job with one reset at that clock.

| Check on the intentionally faulty build | Result |
|---|---|
| Final matrix, memory trace and statistics | All 91 matched the independent reference |
| Multiplier input bytes at reset | 59 mismatches on the reset clock |
| Remaining 32 injections | All input bytes were already zero |

At reset 46 the faulty build keeps (2, 1), (127, −1) and (127, 1) in three cells. The last differing pair survives through clock 88. By 89 all inputs agree again. Since disabled adds cannot consume the old operands, the outputs alone miss the violation. The 59 observations depend on this stimulus and fault. They do not estimate general fault coverage.

## Trace contract and limits

[StreamPins](../src/stream_pins.hpp) samples the working mesh once when the [controller](../src/stream.hpp) commits a clock. The `pins` array aligns with `trace` by index and is bounded at 200,000 cell samples. Each entry starts with generation and mesh advance followed by one array per row-major PE. Fields are left pin, right pin, effective add enable, sum, consumed terms, east tag and value, south tag and value. A tag of −1 denotes an invalid link. Reset is recorded under the cancelled generation. No extra clock is appended at completion.

Python reconstructs accepted byte transfers with the [calendar oracle](../tests/test_stream.py), computes signed prefixes by matrix coordinates and compares every PE field, including load, stall, drain, store and reset. Both pin modes also match the original executable's JSON after removing the extra pin samples, including boundary taps when requested. The suite sweeps 138 reset positions from clock 0 through the first clock after completion, 96 seeded configurations, signed endpoints and invalid options.

This dedicated executable covers the single shared port, periodic readiness, one possible restart and row, column or snake traversal. The [two-channel extension](PIN_BUS.md) adds parallel and write-priority service. Banked replies and multiple resets remain outside this probe. The results describe synthetic C++ runs. External RTL simulation, physical timing and power remain unverified.
