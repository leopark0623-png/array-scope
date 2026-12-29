# A second check inside a 36-bit trace

[Interactive comparison](../sum-guard.html) · [C++ recorder](../src/flight.hpp) · [Python decoder](../verify/flight.py) · [Injected stream](../examples/sum_guard.py) · [Dense sweep](../tests/guard_sweep.cpp)

The [original recorder](FLIGHT.md) misses a transient change from 6,059 to 6,316 at clock 368. Each of its four accumulator readings uses arithmetic modulo 257. Adding 257 to one register leaves every reading unchanged. The next advance compensates for the error, so checking the final matrix also misses it.

## Reproduce

Use C++17, Make, Python 3 and Node.js in the extracted project root. The page works offline. Pick +257, then +67,591. In the second panel compare positions 0 and 12 under the two guards.

```sh
make -j3 build/arrayscope build/probe build/flight build/guard-sweep
python3 -B -m unittest discover -s tests -p test_sum_guard.py
python3 -B examples/sum_guard.py
node tests/sum_guard.cjs
printf '1 1 1 -128 127\n' | build/flight --resume 1 --trace 1 --size 1 --sum-guard 13
```

Use `make guard-check` to include upstream regression studies. For an ordinary run omit `--sum-guard` to preserve the [legacy bit layout](COMPACT.md). The guarded CLI accepts only 13 or 263. The checker requires the expected guard as its fourth argument and rejects a missing or inconsistent format tag.

## How the extra field fits

Each original 9-bit field uses only 257 of 512 codes. Four such values need at most 257⁴ distinct combinations. Encode the four residues as base-257 digits, least significant degree first. Place a new field above them.

```text
index i = row × physical side + column
weight(i) = 1 + (i mod (m − 1))
g = sum(weight(i) × accumulator[i]) mod m
word = r0 + 257 r1 + 257² r2 + 257³ r3 + 257⁴ g
```

A guarded word must be in [0, 257⁴ × m). The JSON flight object carries the modulus once as `guard`. Both 36-bit layouts can represent the same integer with different meanings. Never infer the format from its width. The reference adds weighted input products as the wave advances. The observed field reads actual signed accumulators, including held samples. The reference restarts on tile or generation changes.

| Format | Codes required | Bits per sample | 52 words | 52 words + five 2 × 2 frames |
|---|---:|---:|---:|---:|
| Original spaced fields | Four 9-bit slots | 36 | 1,872 | 2,872 |
| Packed, mod 13 | 56,712,115,213 | 36 | 1,872 | 2,872 |
| Packed, mod 263 | 1,147,329,715,463 | 41 | 2,132 | 3,132 |

These are calculated payload costs at equal window length. A missed trigger exports no frames. The wider format costs 260 extra bits for this run. All three implementations store a 64-bit integer in memory. Costs exclude metadata, host storage overhead, arithmetic, encoding logic and timing. No circuit synthesis, RTL simulation or hardware measurement is implied.

## What the injected runs show

The [test driver](../tests/guard_sweep.cpp) advances a 16 × 16 C++ mesh with inner dimension 31 and signed inputs −128 and 127. All 256 cells multiply on advance 31. Each trial starts from the same clean prefix, changes one sum by δ or changes an unordered pair by +δ and −δ, then samples the recorder. The four δ values are −514, −257, 257 and 514. Python checks trial order, every packed word and the first trigger against independent product counts. Each format sees the same 131,584 trials.

| Format | Single detections / 1,024 | Opposite pair detections / 130,560 |
|---|---:|---:|
| Original | 0 | 0 |
| Packed, mod 13 | 1,024 | 120,144 |
| Packed, mod 263 | 1,024 | 130,560 |

For comparison, the parity of the unweighted sum changes on odd single offsets only. It would catch 512 singles and no opposite pairs. For a weighted check, the pair changes the extra field by δ times the weight difference. Modulo 13, every twelfth position repeats its weight. Modulo 263 the first 256 weights are distinct and none of these four offsets is divisible by 263.

**Coverage depends on the error model.** The 2 × 2 controller experiment injects one live sum error at 368 and reverses it on the next advance. The final output always agrees. Both guards detect +257. Only the wider one detects +3,341. Only the narrower one detects +67,591. Both miss +878,683. Even two different weights can cancel when the offsets are unequal. Adding 514 at position 0 and subtracting 257 at position 1 contributes zero to both weighted checks.

**Control errors need a separate check.** A temporary C++ mutation moves the hold from clock 4 to 3 on the inner product [1,2,3] × [4,5,6]. Both guarded references follow the same shifted enable as the mesh, so neither triggers. The final answer remains 32. Comparing against the clean controller calendar rejects both runs. An independent online check of the advance signal remains open.
