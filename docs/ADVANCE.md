# Did the mesh advance on the right clock?

[ArrayScope](../README.md) · [Interactive timing experiment](../advance.html) · [C++ fault driver](../tests/advance.cpp) · [Decoder](../verify/advance.py)

The mesh can retire the correct matrix at the end of a test even if it consumed a step one clock late. This experiment uses a known input pattern to observe the actual progress of a square mesh through one bit per edge. It assumes the operands and mesh advance together under a common enable. It never reads that enable to form the bit.

![A one-clock delay is invisible with odd operands and visible at clock 4 after changing one byte](../examples/advance.svg)

## Try the counterexample

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `advance.html` locally. Compare the two input choices at clock 4. Remove the bottom-right tap to see why detecting this particular fault is weaker than distinguishing all schedules.

The driver delays the fourth advance by exchanging it with the following hold. At clock 5 both runs have completed four steps. The fault changes no final sum for either input. The two inputs themselves have different reference products.

| Test operand A[0,3] | Three sums on time at clock 4 | Three sums with delay | Expected bit | Recorded bit |
| --- | --- | --- | ---: | ---: |
| −3 | −284, 635, 0 | −269, 0, 0 | 1 | 1 |
| −128 | −909, 635, 0 | −269, 0, 0 | 0 | 1 |

The recorded signal is the XOR of the lowest bits of the top-left, top-right and bottom-right accumulators, sampled after the update. With all odd entries, two low bits flip together at step 4 and cancel. The replacement makes the top-left product even while the top-right product stays odd.

## Exhaustive timing comparison

A 4 × 4 product of depth four takes ten advancing steps. Place four holds anywhere in fourteen clocks after reset. This gives 1,001 possible schedules, including leading and trailing holds. A schedule is uniquely identified only when no other schedule produces its entire recording.

| Observation for one fixed input | Distinct recordings | Unique schedules | Largest indistinguishable group |
| --- | ---: | ---: | ---: |
| Final matrix only | 1 | 0 | 1,001 |
| Three low bits combined, all odd input | 495 | 210 | 9 |
| Same taps, one even input byte | 1,001 | 1,001 | 1 |

The [experiment](../examples/advance.py) runs the C++ mesh and checks every retired value against a Python dot product. A separate [packed pin driver](../src/replay.cpp) consumes the stimulus for every schedule. Its full register CSV must match the [matrix probe](../src/probe.cpp), which is checked against [geometric prefix sums](EDGES.md). Both C++ drivers use the same mesh. The independently computed Python arithmetic and timing provide the reference. The demo derives alternate tap selections from the recorded states at each advancing step.

## Construction and lower bounds

For an n × n tile with inner dimension n, advancing steps are numbered 0 through 3n−3. Cell (r,c) adds a product on steps r+c through r+c+n−1. An odd product flips its accumulator's low bit regardless of the sign. A hold keeps every sum unchanged.

For n ≥ 3 choose all entries odd except A[0,n−1], which must be even. The three taps then flip over disjoint intervals.

| Tap | Steps with an odd product, inclusive |
| --- | --- |
| (0,0) | 0 through n−2 |
| (0,n−1) | n−1 through 2n−3 |
| (n−1,n−1) | 2n−2 through 3n−3 |

Exactly one selected bit flips per advance. XOR consecutive observations to recover the applied schedule, starting from the reset sample. Each tap can cover only n steps. Two cannot cover 3n−2 steps for n ≥ 3. A missed transition would make an adjacent advance and hold interchangeable. Three taps are therefore minimal among fixed XORs of accumulator low bits for this guarantee.

Why change a byte? With every entry odd, each selected tap flips once in each step residue class modulo n. Every class therefore has the same total flip parity. Among 3n−2 steps, some classes have three steps and others have two. A signal that changes at every step cannot have equal parity across those classes. No fixed subset works with all odd inputs for n ≥ 3. Changing one byte suffices. For n = 1 use the only cell. For n = 2 use both diagonal corners. Neither needs a changed byte.

## Reproduce

Use a C++17 compiler, Make, Python 3.10+ and Node.js 18+ from the project root. The last command deliberately exits 1.

```sh
make advance-check
printf '4 1 3\n11110111111000\n' | build/advance | cut -d' ' -f1 > build/delay.bits
python3 -B -m verify.advance 4 11110111111000 build/delay.bits
```

The first line of driver input selects size, calibration (0 or 1) and the zero-based schedule offset of a 10 pair to swap. Use −1 for no injection. Each following line is a complete binary schedule of up to 256 clocks. Each output line starts with the reset bit followed by the post-edge bits, then the final matrix in row-major order. Keep the first field for the decoder. The calibrated delayed trace is `010110101010000`. The recovered schedule is `11101111111000`. The first difference is clock 4 and the enables differ on clocks 4 and 5.

The decoder expects a calibrated test and one ASCII bit string including reset. Exit 0 indicates matching timing. Exit 1 reports a different schedule or an inconsistent number of advances. Invalid input exits 2. The [tests](../tests/test_advance.py) exercise sizes 1–16, check all 65,536 tap subsets for each 4 × 4 input, and inject a one-clock delay at each step for sizes 1, 2, 4 and 16.

## Scope

This is an isolated C++ self-test experiment. The calibrated bit does not certify arbitrary data, partial tiles, local stalls, independent lane faults or arithmetic correctness. The recorded bit and reset alignment must be trustworthy. For a 1 × 1 test, a bit error can turn `011` into `001`, mimicking a delayed advance. Retain full register comparison for diagnosis. The one-bit figure excludes tap routing, XOR logic, sampling and storage control. No RTL simulation, synthesis, timing closure or physical measurement is claimed.
