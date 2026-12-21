# From a delayed read to a wrong sum

[ArrayScope](../README.md) · [Open the retry recording](../divergence.html#retry) · [Reproduction code](../examples/pin_study.py) · [Replay interface](../verify/pins.py)

A final matrix comparison cannot see an intermediate error that cancels. Can a register checker find that error after a retained update, a reset and a long wait for an input byte? This example joins a real C++ stream capture to an isolated compute replay. All matrices are [synthetic](../examples/blind.txt).

## Try it offline

Open the recording from an extracted project ZIP. Select **05 · Retry fault** if needed. At replay clock 50, PE (0,0) receives the right operands but holds 6,060 instead of 6,059. Press **+1** to see it recover. Select **06 · Retry control** to inspect the same product in the unmodified run. The panel below the grid gives bus times for the selected cell. Try a purple hold or a clipped tile.

| Clock on the original bus | Event |
| --- | --- |
| 264 | The initial result commits. The next job starts with a cold cache. |
| 328 → 329 | The retry offers and then accepts A[2,0] = 73. |
| 332 → 365 | B[0,0] = 83 waits across the store and drain. Writes take all 16 eligible slots from 333 through 363. |
| 368 | The first product on retry tile 2 is 73 × 83. A temporary build adds one to the actual accumulator after the advance. |
| 369 | The next advance removes the extra one before retirement. |
| 484 | The retry commits. Every bus record, stored byte and final element matches the clean control. |

The [write-priority experiment](ARBITRATION.md) explains why this read waits. The delay is legal. The arithmetic error is deliberately injected in a temporary source copy, independent of that delay. The production model has no injection switch.

## Reproduce and isolate

From the project root with C++17 and Python, use a fresh output directory.

```sh
make all
python3 -B examples/pin_study.py build/retry
python3 -B verify/edges.py build/retry/case.json
python3 -B verify/edges.py build/retry/tile.json
python3 -B verify/edges.py build/retry/tile.json --compare build/retry/tile.csv --witness build/first.json --html build/first.html
```

The two clean probe commands report 260 and 8 matching samples. The final command **intentionally exits 1** with one bad sum at local clock 1. Exit 2 indicates a malformed capture or a tool failure. The last command compares saved observations. To execute the mutation again, rerun the study with a new directory.

| Files | Meaning |
| --- | --- |
| `case.json`, `pins.txt`, `observed.csv` | All 13 tile epochs. The CSV includes the injected fault. The inputs are identical for both builds. |
| `map.json` | Original clock for each replay edge, tile origins, generation, panel bytes in row-major order and first divergence with its two logical dependencies. |
| `tile.json`, `tile.txt`, `tile.csv` | Only the failing tile through the bad edge. One clear and one advance retain the discrepancy in the saved capture. |

### Which clock is which?

The original stream lasts **485 clocks**. It has 52 inspected MAC or hold edges. An isolated replay keeps those edges, omits bus-only work and inserts 13 local clears for **65 replay clocks**. Each clear maps to JSON `null` and has an all-zero placeholder in the extracted CSV. Those rows are synthetic. The separate C++ probe executes real software clears. The failing sample is bus clock 368, replay clock 50 and isolated tile clock 1. All indices start at zero. Never use replay length to estimate memory performance.

### Packed input format

The first decimal line gives the number of edges. Each subsequent line has eight space-separated fields. The first four are decimal bits or dimensions. The remaining four are lowercase hexadecimal without a prefix or padding. End each line with a newline.

```text
reset enable height width west_valid north_valid west_data north_data
```

Lane zero uses the least significant bit of each mask and the least significant byte of its bus. Signed values use two's complement. On advancing step s, west lane r carries A[r,s−r] and north lane c carries B[s−c,c]. Out-of-range lanes are invalid with byte zero. Holds and clears drive zeros on both masks and buses. A hold preserves the prior **registers**, including valid links. The [edge contract](EDGES.md) bounds dimensions and total samples. The extracted first product has the following file.

```text
2
1 0 2 2 0 0 0 0
0 1 2 2 1 1 49 53
```

## What is checked?

1. The [retention calendar](../verify/retention.py) reconstructs traffic and publication from the input jobs and policy. The [lineage checker](../verify/lineage.py) follows held offers across MAC, store and drain. Only accepted bytes populate a panel. Generation changes clear prior cache identities. An interrupted tile can end early.
2. The [mesh checker](../verify/residency.py) verifies control order, cache hits and every inspected cell using direct prefix sums over the original inputs. The replay packs those inputs independently of the observed register values. The decoder checks the pins against the standalone C++ probe's first column and row on advances, after comparing that probe with Python.
3. The ordered CSV comparator verifies that the first differing field, coordinate, expected and observed values map to the same original edge. A match identifies the expected operand sources. It cannot prove which physical wire caused an error.

Run `python3 -B examples/pin_sweep.py` for 880 clean starts across 13 balanced read masks and 880 paired runs, each missing one eligible read. Rotate through the 17 logical retry reads, 51 or 52 times each. This samples the denial space. The broader arbitration sweep checks timing separately.

| C++ and Python comparison | Total |
| --- | ---: |
| Bus clocks | 832,490 |
| Inspected mesh clocks | 91,520 |
| Inspected PE samples | 366,080 |
| Divergent PE samples in unmodified builds | 0 |
| Extra local clears | 22,880 |

[Tests](../tests/test_pins.py) also move reset through all 61 positions from the first post-commit edge through one edge beyond update completion. They check signed limits, consecutive clears, corrupted pin fields, missing offers and an input denied at 335 and accepted during a store at 339. [Variable shape tests](../tests/test_pressure.py) exercise three port policies across 72 layouts including wider beats.

The retry study and sweep also enable the [input tap](TAP.md). It compares sampled C++ input tokens with the independently reconstructed stimulus and with post-edge link values. The arithmetic injection changes neither comparison.

The two C++ paths share mesh arithmetic. Python provides the independent arithmetic reference. The vectors describe expected boundary inputs reconstructed from validated jobs and accepted panels. There is no physical pin capture, external HDL simulation, synthesis or device measurement here.
