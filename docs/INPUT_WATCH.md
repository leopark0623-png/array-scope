# When a correct response feeds the wrong operands

[ArrayScope](../README.md) · [Open the comparison offline](../input-watch.html) · [Port arbitration](LINK_WATCH.md)

This page describes mode 1. [Modes 2 and 3](LANE_WATCH.md) check per-lane issue clocks and optionally track source lanes across a selector.

The return port can select the right packet and the multiplier can still receive an old value. This experiment changes the data path **after** response acceptance. It tests a synthetic failure in a temporary controller build. The production model has no fault switch.

## Reproduce

Use a C++17 compiler, Make, Python 3.10+ and Node.js 18+. From the project root run

```sh
make input-watch-check
printf '1 2 1 1 1 2 3\n1 2 1 1 1 2 2\n' | build/flight \
  --resume 1 --trace 1 --order snake --size 2 --banks 2 --copy-width 2 \
  --bandwidth 2 --response elastic --response-ready 10 --return-path tagged \
  --latency 1,1,5 --reset-at 3 --replace 1 --sum-guard 13 \
  --check-inputs 1 --inspect 1 --tap 1
```

Expect a clean run with two advances, four valid tokens, a null first mismatch and a sum of 4. The final commit occurs at clock 15. Omit both inspection flags to keep the summary without adding a full lane history. To regenerate the 48 embedded comparisons after a deliberate change, run `python3 -B examples/input_watch.py --write` and review the diff.

## One read, two identities

Open the HTML locally. Start with **Identical bytes** and **Copy bytes and issue labels**. The first job computes [1, 1] × [2, 3]ᵀ. Its replacement computes [1, 1] × [2, 2]ᵀ.

| Clock | Event |
|---:|---|
| 2 | Read the first pair, 1 and 2. |
| 3 | Reset cancels the job while its packet is outstanding. |
| 6 | The new job requests its first pair, also 1 and 2. |
| 7–8 | Both responses are due. The cancelled response waits, then leaves the port. |
| 10 | The port accepts issue 6. The faulty mux delivers issue 2 to the mesh. |
| 12 | The second pair contributes another 2. Both sums are 4. |

The first witness is lane 0 at clock 10. Both active lanes have stale labels. Change the fault to **Copy bytes only**. The label stays current and the old bytes are equal to the new ones, so this substitution is unobservable. Change the job to **Same products, different signs**. The first correct product is (−2) × (−1). Replacing it with 1 × 2 preserves the product while changing both inputs. Select **Drain** to remove the overlap entirely.

## What each check knows

The [C++ monitor](../src/input_watch.hpp) keeps the requested matrices separate from the cache. It counts observed advances, reconstructs clipped tiles in snake order and compares the reduction index and signed value at the actual mesh boundary. Bank tokens carry an optional simulation label with their issue clock. The monitor rejects a label outside the current reset interval or at or after consumption. A hold consumes no tokens. The first mismatch survives a restart.

The [Python audit](../verify/input_watch.py) scatters matrix elements into diagonal frames, checks the port and collects accepted lanes until each advance. It checks the C++ summary and separately returns every difference from the exact issuing request. A plausible but incorrect issue within the same job can pass the online interval check. The offline check catches that substitution. The label starts at the bank grant, so it cannot establish the history of equal bytes upstream of that point.

## Controlled sweep

[Run the experiment](../examples/input_watch.py) with three latency patterns, six ready masks, two policies, four jobs and two fault types. The two fault types copy either just the bytes or the bytes and their source labels. Each acts on the first live response that was outstanding when the cancelled response was discarded.

| Outcome | Runs |
|---|---:|
| No qualifying overlap, identical to reference | 160 |
| Value-only copy with identical bytes and unchanged labels | 22 |
| Detected, output changed | 52 |
| Detected, output unchanged but input values changed | 32 |
| Detected solely by the source label | 22 |
| Total | 288 |

All 106 observable substitutions were flagged on the first affected advance. In 54 of these runs both the original bus trace and arithmetic flight record matched the clean run. The 22 identical value-only copies are a deliberate blind spot. The counts describe this stimulus set only.

The [regressions](../tests/test_input_watch.py) cover resets during loading, compute, output and commit, same-input retry, replacement jobs, signed extremes, clipped tiles, tampered traces and unsupported options. The sweep injects faults only in a two-term dot product. The monitor supports one scheduled reset, single-credit registered returns and unstaged snake traversal. Timing completeness is a separate question. The input monitor follows observed advances. Verification labels and reference matrices are software instrumentation. No RTL simulation, synthesized area or device timing is claimed.
