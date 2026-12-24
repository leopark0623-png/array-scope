# A wrong sum that disappears one clock later

[Offline comparison](../wave.html) · [Input matrices](../examples/wave.json) · [Synthetic VCD](../examples/transient.vcd) · [Importer](../verify/wave.py) · [CSV contract](EDGES.md)

A retry produces the correct final matrix. On a single rising edge, PE (0,0) stores 6060 even though the first product is 73 × 83 = 6059. The next advance compensates for the error. Inspecting only retired results loses the evidence.

The [C++ experiment](../examples/pin_study.py) introduces the error in a temporary build. The [fixture writer](../examples/wave_study.py) encodes its register CSV and packed inputs as a Value Change Dump (VCD). All timestamps here are synthetic. This exercises waveform import before connecting an external simulator. No HDL run or device measurement contributed to these results.

## Find the same event in three views

Extract the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `wave.html`. Step forward once from the orange sample. Switch to **2 clocks** to inspect the smallest retained tile prefix. In **65 clocks · Clean**, select clock 50 to compare the original accumulator. [View the input history](../divergence.html#retry) to follow the B operand from offer at bus clock 332 through acceptance at 365.

| Capture | First divergent edge | VCD tick at 1 ps per tick | Wrong PE samples |
| --- | ---: | ---: | ---: |
| Full replay | 50 | 505000 | 1 / 260 |
| Isolated tile | 1 | 15000 | 1 / 8 |
| Clean full replay | — | — | 0 / 260 |
| Clean tile | — | — | 0 / 8 |

Both errors correspond to **bus clock 368** by the original export's clock map. Local mesh replays insert a reset per epoch and omit bus-only activity. The VCD file alone cannot reconstruct that mapping. Replaying the shorter stimulus on the clean model gives 6059. Reproducing the internally injected error requires the original mutation or the recorded faulty output.

## Import the small example

Run from the project root with a C++17 compiler, Make and Python 3.10+. Choose new output paths. The bundled capture contains one deliberate mismatch, so the second command exits **1**.

```sh
make build/probe
python3 -B -m verify.wave examples/wave.json examples/transient.vcd --half 5000 \
  --csv build/registers.csv --witness build/first.json --html build/first.html
```

Exit 0 means all registers match. Exit 1 means a valid capture differs. Exit 2 indicates a bad input, tooling or file error. The witness records the input prefix, changed cells, local edge and VCD timestamp. The HTML is self-contained.

## Capture contract

Select one module path with `--scope tb` (default) or a dotted path such as `top.tb`. Use a single synchronous clock, zero-delay register updates, binary digital changes and explicit descending ranges [width−1:0] for vectors. Start at #0 with clk low. Give the expected half period in raw VCD ticks. For H ticks per half period, rising edge t is at (2t+1)H. End at the last falling edge. Requiring a known period catches gaps even when removing a clock would leave all registers unchanged.

| Signals | Width in bits | Rule |
| --- | ---: | --- |
| clk, reset, advance | 1 each | Synchronous clear or enable |
| height, width | 5 each | Active rows and columns |
| wv, nv | P each | West and north validity masks |
| west, north | 8P each | Signed bytes, lane zero at the low end |
| ev, sv | P² each | Forwarded valid flags |
| east, south | 8P² each | Forwarded signed bytes |
| acc | 32P² | Signed sums |

P is the square mesh size. Pack cell (r,c) at index rP+c, starting at the least significant end. Drive the eight input buses before the rising edge using [the packed stimulus](../verify/pins.py). Reset and hold use zero boundary data. During hold, a previously valid output can remain valid. Invalid lanes and clipped cells are checked too.

The importer groups all changes at the same timestamp. It rejects input changes coincident with a rising edge because file order cannot resolve a race. It reads the settled output group even when the dump lists a register change before the clock. Missing assignments retain their previous values. Sampled X/Z, missing transitions, duplicate signal writes at one timestamp, or output changes between rising edges after the first sample invalidate a capture. Outputs may start unknown before the first reset. This deliberately narrow format excludes gated clocks, propagation delays, dump gaps, real signals and arbitrary VCD extensions.

A fresh C++ probe must agree with the independent Python dot-product prefixes. The importer checks input lanes separately, then compares every decoded PE sample against those prefixes and checks whole-file agreement with the probe. A waveform that never changed and a missing value-change record can be indistinguishable. A passing trace covers sampled values only.

## Regenerate and test

```sh
make wave-check
python3 -B examples/pin_study.py build/wave-export
python3 -B -m examples.wave_study build/wave-export --check --sweep
```

The Make target also needs Node.js 18+ and a POSIX shell. It recompiles the transient mutation, checks the distributed fixtures and page, and exercises all 528 cell selections. The last two commands preserve a new export and add the bit sweep.

Each PE contributes 50 output bits. Flipping each bit separately for one edge gives 400 cases for the isolated tile and 13,000 for the full replay. All 13,400 were localized to the correct edge, cell and field. These changes affect recorded outputs only. They do not propagate through the mesh. [Additional tests](../tests/test_wave.py) cover nested scopes, same-time ordering, invalid clocks, signed operands, holds, consecutive clears, interrupted epochs and meshes up to 16 × 16.
