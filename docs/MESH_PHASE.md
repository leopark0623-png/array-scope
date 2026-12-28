# Same register trace, different timing

[Interactive comparison](../masked.html#phase) · [C++ sampler](../src/mesh_phase.hpp) · [Python decoder](../verify/mesh_phase.py) · [ArrayScope](../README.md)

On a 3 × 3 mesh, move an advance from stream clock 30 to 29. With zero input matrices at depth nine, the two traces match byte for byte across **549 post-edge cell samples**. All nine cells already carry valid tokens. New zeros replace old zeros and every sum stays at zero. The register CSV omits the product counters, so it cannot distinguish these runs.

An extra bit derived from the mesh changes at clock 29. It recovers the sequence of advances and holds under a common enable, even for operands chosen without a calibration pattern.

![Detection counts by input and observation](../examples/mesh-phase.svg)

## Inspect the first difference

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `masked.html` at section 04. Select **All zeros** and **29 ≡**. At stream clocks 28, 29 and 30 the expected bits are 110 and the recorded bits are 100. The expected pair is hold then advance. The recording decodes to advance then hold. The schedules agree again after the second edge.

Switch to **Constant 2 × −3**. The link operands repeat, but the accumulator changes by −6 on every active product. Switch to **Varying A, zero B** to keep the sums fixed while the operands reveal the change.

## Reproduce the identical files

From the project root use Make, C++17, Python 3 and Node.js 18 or newer. The default replay CSV format is unchanged. The optional `--phase` mode writes one ASCII digit per local clock, including a zero on every reset, followed by a single line ending.

```sh
make mesh-phase-check
build/replay 3 < examples/phase-request.txt > build/request.csv
build/replay 3 < examples/phase-early.txt > build/early.csv
cmp build/request.csv build/early.csv
build/replay 3 --phase < examples/phase-early.txt > build/early.bits
python3 -B -m verify.mesh_phase 3 examples/phase-request.txt --compare build/early.bits
```

The last command deliberately exits 1. It reports the first difference at replay clock 9 and two differing enable decisions. A match exits 0. A malformed capture exits 2. Without `--compare`, the decoder runs the C++ sampler on the provided pins. The [requested pins](../examples/phase-request.txt) and [early pins](../examples/phase-early.txt) are both legal. They differ at local clocks 9 and 10.

## How the sampler works

Let *s* count advances after reset and *K* denote the dot-product depth. Each cell on anti-diagonal *d = row + column* is active when *1 ≤ s − d ≤ K*. The [sampler](../src/mesh_phase.hpp) reads the low bit of the product count at PE (0,0) and visits one east-valid flag per diagonal along the top row and right edge. It never reads the requested enable, step index or operand values.

- At reset, the origin count is zero and no diagonal is active.
- Through advance *K*, the origin count is *s* and the first active diagonal is zero.
- During drain, the origin count stays at *K* and the first active diagonal is *s − K*. The last legal advance still has an active cell.

The two numbers therefore sum to *s*. XOR of their low bits yields *s* modulo two. A hold preserves the result. An advance flips it. The decoder compares consecutive samples within each epoch, restarting at each known reset. This covers clipped rectangles and interrupted tiles as long as the mesh advances coherently and every edge is sampled.

The 61 local clocks require 61 logical bits for this timing check. The original five fields use 50 logical bits per cell, or 27,450 across the same capture, excluding coordinates and text encoding. Keep those fields for numerical diagnosis. The smaller recording relies on an existing model counter and a scan of up to *H + W − 1* valid flags. A hardware design would need a counter bit or equivalent state, selection logic and routing. No area, timing or power figures have been measured.

## Evidence and limits

The [study](../examples/mesh_phase_study.py) runs four synthetic 5 × 9 by 9 × 5 products. Each C++ stream takes 159 clocks with a four-byte port and patterned memory readiness. The replay keeps the 57 mesh edges and adds four local resets. It retains absolute clock labels and excludes memory-only clocks. Only the isolated replay exchanges adjacent advances and holds. The C++ memory controller is not rerun with faulty timing.

For each input the test exchanges each of nine holds with either neighbor. Valid bits detect 10 of 18 exchanges, including those that change the edge of the wavefront. For zero operands the complete five-field CSV detects those same ten. The extra bit detects 18 of 18 per input. This extends the [shorter experiment](HOLD_TIMING.md), where no two adjacent advances shared a valid pattern. The earlier [three-tap experiment](ADVANCE.md) uses a calibrated square workload and accumulator bits.

The [shape sweep](../tests/phase_shapes.cpp) checks all 32,768 combinations of height and width from 1 to 16 and depth from 1 to 128 on a 16 × 16 mesh with zero operands. It checks 2,605,056 advances. [Python tests](../tests/test_mesh_phase.py) exercise additional mesh sizes, reset boundaries, holds, truncated tiles, malformed inputs and an independently scheduled stream. The packed driver and matrix probe share a C++ mesh. Python also checks dot-product prefixes independently. Node exercises all 72 comparisons in a simulated document.

A changed bit can also come from a damaged recording. For instance, flipping the middle bit of 011 gives 001, exactly the record for a delayed single advance. The decoder reports disagreement and cannot infer the cause. A correct phase also says nothing about the numerical product, individual cell enables or a skipped sample. These are software experiments. Browser rendering, external RTL simulation and physical hardware remain unverified.
