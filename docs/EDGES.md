# Comparing register captures

[ArrayScope](../README.md) · [First divergence viewer](../divergence.html) · [Python comparator](../verify/edges.py) · [Mesh driver](../src/probe.cpp)

A matrix can be correct even when intermediate values are wrong. This experiment observes the registers of every processing element (PE) after every edge. The observation boundary is the compute mesh. This isolated test bypasses the cache, port scheduler and output sink. Clocks here are local to the probe.

For packed signals and a known clock period, [import VCD changes](WAVE.md) to check both the stimulus and the resulting register CSV.

[Follow a signed multiply through a full stream](MASKED.md) to compare the first failure prefix with a shorter, fully drained example that also reproduces cancellation.

## Reproduce a failure

From the project directory, run the following commands with new output paths. The tool refuses to overwrite files.

```sh
make
python3 verify/edges.py examples/edges.json --capture build/clean.csv
python3 verify/edges.py examples/edges.json --compare build/clean.csv
python3 verify/edges.py examples/edges.json --compare examples/sign.csv --html build/report.html --witness build/prefix.json
```

The first two Python commands exit 0 with 126 matching PE samples. The last intentionally exits 1. Open the generated HTML offline to inspect the imported trace. The [expected witness](../examples/sign-prefix.json) retains both matrices, just the controls through the first bad edge and all mismatched rows at that edge. This is a chronological prefix. No matrix minimization is attempted. With the same faulty implementation, driving its `case` again must reproduce the failure. Exit 2 means invalid input, I/O failure or driver failure. A missing, extra, malformed or reordered record invalidates the capture even after a numerical discrepancy.

Run `make check` to compile the three [mutations](../examples/mutations.py) independently in temporary build directories, re-drive each failure prefix, and compare all saved examples byte for byte. The original source files stay unchanged. Source edits that remove a mutation target require the test to be reviewed. The entire four-way demo is in [divergence.html](../divergence.html).

## Stimulus

The [fixture](../examples/edges.json) is hand specified. `size` P is 1–16. Each of 1–256 epochs supplies row-major signed INT8 matrices `a` (H × K) and `b` (K × W), and an `enable` bit string. H and W are each 1–P and K is 1–128. Each epoch starts with one synchronous reset edge before the string. A 0 freezes all registers. A 1 advances the wavefront by one step. An epoch may stop early, or drain completely after K + H + W − 2 advances. An empty string gives a reset only. The next epoch can change inputs and dimensions. At most 200,000 PE samples are allowed, including resets and holds.

For a future hardware driver, number advancing steps s starting at zero after reset. Apply A[r,s−r] to the west input of row r and B[s−c,c] to the north input of column c before an advancing edge. Use invalid zero outside the matrix. Mask cells outside the active rectangle. Each link crosses one PE per advancing edge. Sample **after** register updates settle. A held valid operand stays visible and does not add another product.

## CSV interface

Emit this header, then one decimal row per PE per clock, in strict clock, row, column order starting at (0,0,0). Include all P² cells even on reset, hold and clipped tiles.

```csv
clock,row,col,e_valid,east,s_valid,south,sum
0,0,0,0,0,0,0,0
```

The valid fields are bits. East and south are signed bytes and must read zero when invalid. Sum is a signed INT32. Unknown or high-impedance values are invalid captures. The coordinate is a zero-based route through the CSV. The stimulus specifies each edge's reset and enable state. The comparator checks the effects on the registers. It cannot independently observe internal control wires or distinguish two faults with identical outputs.

For a cell (r,c) after u enabled edges, q = u − 1 − r − c. The reference obtains the operand pair directly from A and B when 0 ≤ q < K. It indexes an unbounded integer prefix sum at clamp(q + 1, 0, K). This avoids duplicating the C++ link propagation algorithm. Inactive cells always read zero. One sample counts as a mismatch if any of its five fields differ. Ties on the same clock use row-major order. The tool reports the first observed difference, which may occur downstream of the physical cause.

## Results on the two-epoch fixture

| C++ build | First edge | Cell | Expected → observed sum | Mismatched PE samples out of 126 |
| --- | ---: | --- | ---: | ---: |
| Unmodified | None | — | — | 0 |
| Multiply east as unsigned | 2 | (0,1) | −384 → 384 | 3 |
| Clear accumulators on hold | 3 | (0,1) | −384 → 0 | 33 |
| Retain accumulators on reset | 10 | (0,0) | 0 → 10 | 36 |

At (0,1), the correct first two products are −128 × 3 and −1 × −3. Misreading the bytes gives 128 × 3 and 255 × −3. Both partial sums reach −381 at clock 4. Cell (0,2) recovers one clock later. All nine sums match at the first tile's last edge. The hold and reset mutations test different control failures. These are injected C++ defects. No HDL simulator, synthesis or device measurements contributed to this table.

[Automated checks](../tests/test_edges.py) also cover seed 31987 across 128 epochs, interrupted tiles, consecutive resets, a 16 × 16 mesh at K = 128, malformed CSV and independent corruption of all five fields. The max-product case reaches 2,097,152 in all 256 accumulators. The HTML viewer stores a full reference per clock plus differing values. Above 180 clocks it groups adjacent clock segments and keeps the slider precise to one edge.
