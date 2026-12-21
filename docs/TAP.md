# Two faults that cancel at the first register

[ArrayScope](../README.md) · [Interactive comparison](../boundary.html) · [Temporary C++ mutations](../examples/tap_study.py) · [Input checker](../verify/tap.py)

A correct final matrix can hide a transient error. Even every post-edge register can look correct when two faults cancel. This experiment records the exact operands presented to the C++ mesh before storage. It compares them with previously accepted bytes and with the first column and row after storage.

## Try the experiment

Extract the project ZIP and open **boundary.html**. Leave **Both faults** and multiplier **0** selected. Change **Evidence** from output to register to input tap. The number of compatible recordings falls from **4 to 2 to 1**. Switch the multiplier to **1** and repeat. Now the output alone eliminates two cases, but adding the register eliminates none. This count is specific to the four tested hypotheses.

## Why a read at clock 16 is misleading

The [zero multiplier](../examples/cache-0.txt) and [unit multiplier](../examples/cache-1.txt) cases use a 1 × 1 mesh with depth two. The order of row-major tile IDs is 0, 2, 3, 1. At clock 4, the cache accepts A[1,0] = 9 for the second tile. The third tile reuses that panel. On its first multiply at clock 16 the port carries −7 for the **next** tile. The later request is legitimate. Using that byte in the current product would be an error.

The first injected defect selects this prefetch in place of the cached byte. The second flips the upper nibble while writing the east link. In signed INT8 the values 9 and −7 have bit patterns `09` and `f9`. Applying both substitutions restores 9 before the multiply. Only the temporary build contains these switches.

| C++ run | West input | East register | C[1,1] with B[0,1] = 0 | C[1,1] with B[0,1] = 1 |
| --- | ---: | ---: | ---: | ---: |
| Clean | 9 | 9 | −15 | −6 |
| Wrong prefetch | −7 | −7 | −15 | −22 |
| Register fault | 9 | −7 | −15 | −22 |
| Both faults | −7 | 9 | −15 | −6 |

The cell computes the east byte times B[0,1], then adds −3 × 5. For each multiplier, the script compares **every field except the tap**. Clean and double-fault records are identical. The two single-fault records are also identical to each other. Observing only the port and the stored registers cannot separate either pair.

## Reproduce

From the project root with C++17 and Python, use a new output directory.

```sh
make all
python3 -B examples/tap_study.py --out build/diagnosis
python3 -B verify/edges.py build/diagnosis/0-case.json --compare build/diagnosis/0-both.csv
python3 -B verify/edges.py build/diagnosis/0-case.json --compare build/diagnosis/0-prefetch.csv
```

The first CSV comparison returns 0 despite both injections. The last **intentionally exits 1** at replay clock 7, corresponding to bus clock 16. Compare `0-latch.csv` to get the same divergence. The study prints separate input and latch error counts for every run and saves raw JSON, [packed boundary vectors](PINS.md#packed-input-format) and post-edge CSV. Captured vectors include the presented data even when it is wrong. Local clears are synthesized during export. Replaying input bytes alone cannot reproduce an injected defect inside a register.

To inspect the production model without any mutations, run the following command.

```sh
./build/arrayscope --resume 1 --trace 1 --inspect 1 --tap 1 --size 1 --cache 2 --bandwidth 1 --stage 2 --path 0,2,3,1 < examples/cache-0.txt
```

### Observation contract

- Each entry of `boundary` matches one inspection cycle. There are P west lanes in row order, then P north lanes in column order. Each lane carries `[q, signed_byte]`. The inner index q is a software diagnostic tag. Zero with a valid tag is a live operand. The sentinel `[-1,0]` denotes an unused lane.
- On advances, the [mesh](../src/model.hpp) copies its actual west and north tokens before assigning the PE registers. A hold skips the mesh and emits idle input slots. Old link registers can stay valid during that hold. Clipped lanes are idle. No row is inserted for a bus-only edge or a local tile clear.
- [Replay](../verify/pins.py) checks accepted panel contents against the jobs, then checks lane timing and bytes against those panels. The second comparison checks the presented valid bit and byte against the first stored link. Read both `result['tap']` and `result['first']`. The latter describes post-edge mismatches only. The tag is absent from the packed pin format, so two repeated bytes can conceal an index error there.
- A missing tap is allowed on legacy traces. A tap audit requires it. Shape, order, ranges and invalid-lane encoding are checked separately from numerical mismatches. The [retention calendar](../verify/retention.py) remains responsible for the complete memory protocol.

### Cost and limits

The tap adds 2P lane records per inspected clock. For the zero multiplier command above the JSON grew from 5,208 to 5,503 bytes with the tap enabled. This is serialized software trace size. The tap does not consume a simulated bus cycle. [Noninterference tests](../tests/test_tap.py) compare the entire remaining JSON for 48 seeded problems with and without the tap.

Run `python3 -B examples/pin_sweep.py` to check 880 clean and 880 delayed schedules. Across 91,520 inspected clocks, including 17,600 holds, the 2 × 2 model has 366,080 input lane slots, of which 128,480 are valid. No input or latch mismatches occurred in these unmodified runs. This lane count happens to equal the number of PE samples at P = 2 because 2P = P².

The comparisons localize discrepancies between observations. They cannot uniquely identify arbitrary causes, errors inside an unobserved interval or defects shared with the monitor. These are synthetic software tests. No external RTL simulation, synthesis results or hardware measurements are claimed.
