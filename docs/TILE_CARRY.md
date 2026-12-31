# Can fewer transitions come in larger bursts?

[ArrayScope](../README.md) · [Offline comparison](../tile-carry.html) · [Trace generator](../examples/tile_carry.cpp) · [Independent reference](../tests/test_tile_carry.py)

A processing element (PE) starts every output tile with empty links and a zero sum. Its multiplier inputs have a different lifetime. Once the adder is disabled, the previous input bytes can stay on those pins until the next useful pair arrives. What does this change when the memory scheduler moves between tiles?

## A seven-clock counterexample

Multiply the row [1] by the matrix [−16, 15] on one PE, in row order. Use two cache slots, eight bytes per clock, no staging and no stalls. The first tile loads A and B, multiplies and stores. The second reuses A, loads the new B, multiplies and stores.

| Sample | Clear pins | Carry pins | Clear flips | Carry flips |
|---|---|---|---:|---:|
| Clock 2, first multiply | 1, −16 | 1, −16 | 5 | 5 |
| Boundary before clock 4 | 0, 0 | 1, −16 | 5 | 0 |
| Clock 5, second multiply | 1, 15 | 1, 15 | 5 | 8 |
| Final clear | 0, 0 | 0, 0 | 5 | 5 |
| **Total** | | | **20** | **18** |

All other samples have zero data transitions. In two's complement, −16 is `11110000` and 15 is `00001111`. Carry switches all eight right bits together. Clear splits the transition over two observations and also toggles the left input twice. Deleting a zero waypoint cannot increase total Hamming distance, yet the largest individual distance can increase. Set the pin reset to tile 1 in the inspector to make both traces identical.

## Reproduce

Use Make, a C++17 compiler, Python 3.9+ and Node.js 18+ in the project directory.

```sh
make tile-carry-check
python3 -B examples/tile_carry.py
python3 -B examples/tile_carry.py --json > build/tile-carry.json
printf '1 8 0 2 0 -1 row 1 1 2 1 -16 15\n' | build/tile-carry
```

The last command prints the small counterexample. The probe takes whitespace-separated side (1–4), bytes per clock (1–64), stage bytes (0–1024), cache slots (2–16), stalls (0 or 1), zero-based tile index for a forced pin reset (−1 disables it), order (row, col or snake), then M, K, N and row-major signed INT8 matrices A and B. M and N range from 1 to 8, K from 1 to 128.

## Controlled comparison

Both modes use [Hold](OPERAND_ISOLATION.md) inside each tile. A zero product consumes a term with the adder disabled. **Clear** resets all PE registers at a tile boundary. **Carry** keeps only the 16 multiplier input bits per PE, including across clipped tiles where some cells sit idle. The next tile cannot inherit a valid tag, arithmetic state or add enable. A forced boundary reset also discards those 16 bits. It leaves the memory schedule and cache intact. Mid-tile aborts are outside this experiment.

The probe runs [schedule and execute](../src/model.hpp) on the same plan with direct inputs, Clear and Carry. Multiplies use the selected pins. A stalled edge freezes stored state and suppresses effective addition. Loads, stores and stalls all contribute to elapsed time. A separate begin sample exposes the state before each tile and an end sample clears the mesh. These markers consume no model clocks. A marker and the next advance can share a clock index, so the largest **sample** is a logical transition count. It cannot predict a physical peak current.

The [synthetic sweep](../examples/tile_carry.py) crosses two input patterns, three traversals, two bus widths, two stage capacities and two stall settings. A 2 × 2 array computes a 5 × 16 by 16 × 5 product in nine tiles with two cache slots. These rows use 8 bytes per clock and a 64-byte staging buffer.

| Pattern / order | Stalls | Clocks | Read bytes | Clear total / max | Carry total / max | Enable changes per run |
|---|---|---:|---:|---:|---:|---:|
| Repeated / row | Off | 177 | 320 | 700 / 60 | 146 / 52 | 400 |
| Repeated / snake | Off | 177 | 272 | 700 / 60 | 142 / 54 | 400 |
| Dense / row | Off | 177 | 320 | 3280 / 37 | 3120 / 42 | 50 |
| Dense / row | On | 208 | 320 | 3280 / 37 | 3120 / 42 | 200 |
| Dense / snake | Off | 177 | 272 | 3280 / 37 | 3112 / 39 | 50 |

Repeated rows alternate a fixed negative left value and zero, with a fixed negative value per right column. Dense inputs vary without zeros. The repeated pattern rewards reuse far more. With dense inputs, pauses break continuous add sequences, raising control activity while pins hold still. Snake reads 48 fewer bytes than row order. Both finish in 177 clocks because lookahead hides 26 and 32 read clocks respectively. Carry leaves the number of scheduled cycles unchanged.

## Trace and checks

With staging enabled, bus rows give panel, start, exclusive end, tile, bytes and lookahead flag. Without staging, the ordinary load and store phases give bus occupancy. Each event gives phase, clock, tile, step and one group per row-major PE. The group contains east tag and value, south tag and value, count, sum, left and right multiplier inputs and effective add enable. The last two fields count data flips and enable changes across the mesh. The clear and carry summaries give clocks, read bytes, write bytes, hidden clocks, peak staged bytes, terms, total flips, largest sample, enable changes and row-major outputs.

Python reconstructs cache residency from the most recent distinct tags and enumerates feasible prefetch subsets. It derives link arrivals from coordinates and recomputes signed dot-product prefixes. Tests compare every trace field across 48 schedules, 128 seeded cases, signed extremes, clipped tiles, reset and malformed inputs. Corrupted bus, accumulator, pin, enable and peak observations must fail. The offline panel embeds C++ output that the tests regenerate.

These counts exclude clock trees, glitches, capacitance, retention logic and interconnect. No area, timing closure or power measurements are available. The full ready/valid streaming controller and HDL comparison remain separate work.
