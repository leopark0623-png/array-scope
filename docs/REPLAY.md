# Can the captured inputs explain the register trace?

[ArrayScope](../README.md) · [Raw pins](../examples/cancel.txt) · [Observed registers](../examples/cancel.csv) · [Input tap](TAP.md)

A controller can issue the wrong operand. A register can also store a different value from the one presented. To separate those questions, feed the captured inputs directly into a clean [C++ mesh](../src/replay.cpp). The driver needs only the array side length and a packed edge file. It has no access to a job, matrix, cache or memory trace.

## Try a 12-clock capture

Run these commands from the extracted project with C++17 and Python 3. Use fresh output paths.

```sh
make all
build/replay 1 < examples/cancel.txt > build/clean-replay.csv
python3 -B -m verify.replay 1 examples/cancel.txt --compare build/clean-replay.csv
python3 -B -m verify.replay 1 examples/cancel.txt --compare examples/cancel.csv --html build/diff.html --prefix build/until7.txt
```

The first comparison passes. The second **intentionally exits 1**. Open `build/diff.html` offline. At clock 7, PE (0,0) receives −7 × 1. The recorded east link and sum both say 9. Press **+1**. Both paths now multiply −3 × 5, so the link agrees again. The earlier difference of 16 persists in the sum, **−22 expected versus −6 observed**. The next local clear removes the difference.

The eight edges in `build/until7.txt` suffice to compute the expected values through the first discrepancy. Running `build/replay 1 < build/until7.txt` ends with −7. To reproduce the faulty register itself, regenerate the temporary mutations below. Exit 2 indicates malformed input or a tool error. The Python command validates the clean replay against independent prefix sums before comparing any supplied CSV. It checks the entire CSV before emitting a witness.

## Separate two comparisons

```sh
python3 -B examples/tap_study.py --out build/diagnosis
```

The study records four runs with each of two multipliers. For multiplier 1, compare the final sum for tile (1,1) before its clear. The intended answer is 9 × 1 + (−3) × 5 = −6.

| Temporary injection | West byte at local clock 7 | Clean replay of pins | Recorded sum | Replay differs from plan | Recording differs from replay |
| --- | ---: | ---: | ---: | --- | --- |
| None | 9 | −6 | −6 | No | No |
| Wrong prefetch | −7 | −22 | −22 | Yes | No |
| Latch bit flip | 9 | −6 | −22 | No | Yes |
| Both | −7 | −22 | −6 | Yes | Yes |

Each `.txt` file contains the sampled inputs, each `.csv` the observed registers and each `.replayed.csv` the clean response to those inputs. With multiplier 0 all four sums are −15. The wrong east byte remains visible for one edge in the latch comparison. The [original job and bus history](TAP.md) are needed to tell whether the intended byte was supplied. These comparisons narrow the affected interval under the injected fault model. A broken recorder could also cause a discrepancy.

## Two ways to check a missing depth

The [packed format](PINS.md#packed-input-format) omits reduction depth K. Each epoch begins with a clear. Size P is 1–16, active height and width are 1–P, and K is 1–128. There may be 1–256 epochs and at most 200,000 PE samples including local clears. Use one space between fields and LF after every line. The driver stages the whole CSV until validation completes so a bad final line cannot leave a plausible partial trace.

- C++ decodes up to 16 signed bytes per bus, starting at the low nibble. Lane zero must be valid for exactly K advances. Its first absence fixes K if that absence is seen. The driver checks the resulting diagonal mask on every lane. A hold consumes no advance. A drain can advance even with both masks empty.
- [Python](../verify/replay.py) intersects constraints from all lanes. At advance s, lane i with q = s − i ≥ 0 implies K ≥ q + 1 if valid and K ≤ q if absent inside the active shape. After n advances, K ≥ n − height − width + 2. An empty interval rejects the trace.
- A reset can interrupt a tile. Python chooses the smallest feasible K and fills unseen values with zero. At PE (r,c) a product q arrives on advance q + r + c, after or on both input advances q + r and q + c. Thus no unseen value can influence an observed prefix. The reconstructed matrices are only one compatible completion.

## Regressions and limits

```sh
PYTHONPATH=tests python3 -B -m unittest -v test_replay
python3 -B examples/replay_masks.py
python3 -B examples/pin_sweep.py
```

- [Tests](../tests/test_replay.py) difference consecutive sums for all 65,536 signed byte pairs. A 16 × 16 tile at depth 128 reaches 2,097,152 per cell for two all-−128 operands. Tests cover interrupted epochs, consecutive resets, clipped shapes, holds, unknown digits, oversized fields and trailing corruption.
- The [mask sweep](../examples/replay_masks.py) uses P = 2 and zero payloads. After each of 31 distinct legal prefixes of zero to four advances following reset, try all 16 next mask pairs. Both decoders accept 35 and reject 461, matching direct forward enumeration over all four shapes and depths 1–128.
- In the [paired schedule sweep](../examples/pin_sweep.py), the packed C++ output matches the stream CSV byte for byte across 880 controls and 880 delayed runs. Python also agrees on 457,600 PE samples. This includes 366,080 inspected samples and 91,520 synthetic clear samples. Local replay clocks omit memory-only work.

Both C++ drivers share the production mesh. Python checks arithmetic independently. These are synthetic software captures. The experiment establishes neither RTL equivalence nor physical timing.
