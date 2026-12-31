# Can forcing a zero product to zero increase switching?

[ArrayScope](../README.md) · [Offline inspector](../operand-isolation.html) · [C++ trace](../examples/operand_isolation.cpp) · [Independent checks](../tests/test_operand_isolation.py)

A zero in one operand guarantees a zero product. Should the cell drive **both** multiplier inputs to zero? Try clock 1 of the alternating example. For cell (0, 0), the east and south links carry 0 and −1. The product counter advances to two and the sum stays at one. All three policies must preserve those facts.

| Policy | Multiplier pins on this clock | Bits changed | Accumulator |
|---|---|---:|---|
| Direct | 0, −1 | 8 | Add 0 |
| Clamp | 0, 0 | 16 | Add 0 |
| Hold | −1, −1 | 0 | Disable add |

The previous pair was (−1, −1). Each −1 has eight set bits. Clearing the constant right operand therefore costs eight extra flips, then restoring it costs eight more. With Hold the multiplier still sees a product of one. Enabling the adder would incorrectly increment the sum to two.

## Run it

Use a C++17 compiler, Make, Python 3.9+ and Node.js 18+ from the project root. The HTML already contains the four traces.

```sh
make isolation-check
python3 -B examples/operand_isolation.py
python3 -B examples/operand_isolation.py --json > build/captures.json
printf '1 1 1 2 AA -1 0 -1 -1\n' | build/operand-isolation
```

The probe reads one whitespace-delimited case. Supply mesh side (1–8), tile height and width (1–side), depth (1–128), a schedule (up to 512 clocks), then signed INT8 A and B in row-major order. A has height × depth entries and B has depth × width. A schedule uses `A` to advance, `H` to stall and `R` to discard partial work and restart the same inputs. A complete wavefront takes depth + height + width − 2 advances. The last segment must finish. The probe retires that segment and appends a final clear (`C`).

Each line gives zero-based clock, row-major cell index, east tag and value, south tag and value, count and sum. Three groups follow in Direct, Clamp, Hold order. Each contains left pin, right pin, effective add enable and input flips since the previous clock. The final line gives valid product count including discarded work, three pairs of data flips and enable transitions, then the final output matrix in row order.

## Measured in synthetic traces

Each entry below shows **input bit flips / add-enable transitions** summed over all cells from zero initial state through clear. The first three cases each use four cells, depth 16, 18 advance clocks and 64 valid terms. Mixed left inputs are identical across the middle rows.

| Inputs | Direct | Clamp | Hold | Retired output in row order |
|---|---:|---:|---:|---|
| Alternating −1 and 0, fixed −1 | 576 / 8 | 1,024 / 8 | 128 / 64 | 8, 8, 8, 8 |
| Mixed, fixed −1 | 304 / 8 | 560 / 8 | 224 / 40 | 5, 5, −5, −5 |
| Mixed, varying right | 544 / 8 | 516 / 8 | 364 / 40 | 2801, 2796, 2724, 2729 |
| Clipped 2 × 1, reset and stalls | 86 / 10 | 72 / 10 | 72 / 10 | 32513, −127 |

For the first row, Direct flips 16 bits at entry, 8 at each of 15 changes and 8 on exit per cell. Clamp flips 16 bits at entry and at each change. Hold flips 16 bits at entry and 16 on clear. Multiplying each count by four gives the chart. The enable counts tell a different story because Hold alternates between adding and skipping.

## Design and validation

The probe opts into `ARRAYSCOPE_ISOLATION` in [Mesh](../src/model.hpp). The [pin policy](../src/operand_isolation.hpp) acts after forwarding, before multiplication. Direct and Clamp clear invalid pairs. Hold retains the last pair with nonzero product across bubbles and zero terms, and gates accumulation. A stall freezes pins, links and sums and suppresses the effective enable. A reset clears every cell. These are logical samples at clock boundaries.

Within each reset interval the Hold data path visits a subsequence of the Direct and Clamp pin words, including the same zero endpoints. Removing intermediate words cannot increase total Hamming distance. For each bit that differs between two endpoints at least one transition was required on any path between them. This bound applies to **total pin flips**. It says nothing about peak flips on one edge or switching elsewhere.

Python reconstructs each PE from the number of advances since reset minus its row and column delays. It evaluates fresh dot-product prefixes and finds the last nonzero pair by searching backward. The tests cover all 65,536 signed byte pairs packed into eight 8 × 8 runs, 128 seeded schedules with interruptions, accumulator endpoints, clipped cells, invalid input and corrupted observations. The inspector test checks the highlighted bits and add decisions in all 272 cell-clock views.

Hold can require 16 retained data bits per PE if there are no reusable multiplier input registers, plus zero detection, selection and control logic. The comparison counts one effective enable per PE separately. It omits switching in those extra circuits, internal multiplier glitches, routing, clock load and technology-dependent capacitance. The results do not establish energy savings, physical timing, area or speedup. The probe drives a single tile with explicit stalls. Full memory scheduling and external RTL verification remain open.
