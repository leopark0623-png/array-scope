# When the slow slot stops moving

[Compare calendars offline](../phase-gaps.html#transfer) · [C++ controller](../src/paired_pause.hpp) · [Offline compiler](../examples/compile_feedback.cpp) · [Experiment](../examples/pause_transfer.py) · [Independent checks](../tests/test_pause_transfer.py)

In a synthetic batch of 64 integer matrix jobs, a controller gets two noisy duration readings and picks three two-clock pauses. A slow read normally moves from slot 59 to slot 60 of a repeating 64-clock memory schedule at local clock 133 of each job. What happens if it stays in slot 59?

A **36-byte** lookup optimized for the moving slot reaches 546 extra clocks on the stationary calendar. Recompiling with a stationary limit brings that peak down to **454**, at the cost of 14 more clocks in the moving worst case. The controller has no calendar input.

## Reproduce

Use C++17, Make, Python 3.10+ and Node.js 18+ from the extracted project directory.

```sh
make phase-gaps-check pause-transfer-check
python3 -B examples/pause_transfer.py --deadline 19
python3 -B examples/pause_transfer.py --deadline 20
```

Open `phase-gaps.html`, select **Change memory timing**, then **Stationary peak**. At warm phase 1,772 the compact plan loses 546 clocks to the stationary optimum. The guarded table loses 396 on that same input. **Guard costs 708** shows the reverse trade-off at warm phase 32 on moving memory. The offsets change the readings only.

## Results in simulated clocks

Every entry measures excess over the fastest schedule with the same six idle clocks, full information and permission to pause after job one. The mean weights 2,112 starts and two setups equally at accurate readings. The peak includes all 25 pairs of integer offsets from −2 through +2, giving 105,600 cases per calendar per policy.

| Policy | Table bytes | Moving mean | Moving peak | Stationary mean | Stationary peak |
|---|---:|---:|---:|---:|---:|
| Fixed after 17, 32, 51 | 3 | 817.71 | 1,248 | 225.79 | 454 |
| Fine, both readings | 235 | 735.36 | 1,234 | 221.06 | 546 |
| Compact | 36 | 781.92 | 1,234 | 226.70 | 546 |
| Guarded | 36 | 781.40 | 1,248 | 217.96 | 454 |

The fine table has the lowest moving mean. The compact version saves 199 bytes and gives back 46.56 clocks of that advantage. Dividing the first duration by 64 and the second by 16 preserves more detail in the second reading. These widths were selected in a moving-calendar sweep under a 39-byte data budget. Other quantizers could do better.

The stationary calendar is a transfer test for the frozen fine and compact tables. **Guarded uses both calendars during compilation.** The lower stationary peak for that table is an in-sample guarantee. For instance, at delayed phase 256 with both readings two clocks low, its stationary excess is 396 versus 106 for compact. A bound on the maximum permits individual losses.

## Implementation

- First and second jobs run back to back. Job three allows time for a lookup. Only the two reported durations cross the runtime interface. Subsequent commits advance a counter.
- The two compact versions each use a 3 × 6 array of 16-bit [combination ranks](PAIRED_PAUSE.md). Floor division gives row bins 13–15 and column bins 55–60. Seventeen cells are reachable on moving memory. An unused cell (15, 58) stores 65,535. Missing or out-of-range bins fall back to 17, 32, 51.
- Each 36-byte count covers a single policy array. The comparison binary includes several tables. Separate costs include the four-byte batch state, fallback, code, duration capture and decoding. No synthesis area or physical lookup time is inferred.
- Compact minimizes the moving peak then the moving nominal total. Guarded discards candidates exceeding the fixed plan's stationary peak on any compatible stationary case. It minimizes the remaining moving peak, then the sum of accurate-reading losses on both calendars under that common moving cap. The earliest triple breaks ties. Stationary-only bins keep the fixed fallback.

## Why the extra 14 clocks are necessary here

The same bin pair (13, 57) can result from true durations 830–897 and 910–929 after allowing for reading error. Across calendars this leaves 217 distinct combinations of calendar, phase after job one and best remaining cost. Each requires the same action because the controller sees only the bins.

An independent Python test tries **all 35,990 triples** after jobs 3 through 63. Every triple violates at least one requirement in this group, either a stationary excess at most 454 or a moving excess below 1,248. The guarded implementation attains both 454 and 1,248 across the complete sweep. This proves the moving lower bound for this quantizer and stationary constraint. It does not cover richer sensors or adaptive replanning.

## Decision deadline

Recompile compact while delaying the earliest legal pause. This changes the available schedules, with no extra idle clocks. Waiting until job 19 still allows a peak of 1,234. At job 20 the best compiled peak rises to 1,294. The legal sets are nested, so all later deadlines lose the original bound. This experiment models a scheduling restriction. It does not measure how long the decoder takes.

## Verification boundary

The [calendar generator](../examples/phase_chain.py) checks signed products, global handshakes and read acceptance. The audit regenerates the [stationary durations](../examples/stationary.csv) with 4,224 C++ runs. The moving page has its own 10,560-flight audit. The sweep composes those job durations. Four selected cases also replay complete sequences with fresh C++ jobs. Python checks reference costs against a separate [C++ reverse recurrence](../tests/finite_oracle.cpp). [Node tests](../tests/pause_transfer.cjs) compare the page's control logic with the executables using a minimal DOM.

The two deterministic schedules share the same matrix, ports and reply masks. Real memory traffic, mid-batch changes between calendars, browser rendering, RTL and hardware performance remain unverified.
