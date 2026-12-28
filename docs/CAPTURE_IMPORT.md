# When nine differences hide four errors

[Open the offline inspector](../masked.html#capture) · [Packed pins](../examples/masked-pins.txt) · [Injected CSV](../examples/masked-observed.csv) · [ArrayScope](../README.md)

Two synthetic C++ runs disagree with a saved trace at **exactly the same nine clock and cell coordinates**. Only one fails when checked against the operands it received. A list of differing locations loses the distinction.

## Try the two runs

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `masked.html` with its `examples` folder intact. Scroll to section 03. The first two sections stay on the [original experiment](MASKED.md).

1. Select **Changed input**. The first west byte changes from hexadecimal `80` to `81`. At clock 1 the signed product at PE (0,0) changes from −128 × 2 to −127 × 2. The observed sum of −254 agrees with the new input.
2. Select **Changed input + fault**. The temporary C++ variant treats −127 as 129. The register reads 258 instead of −254, a difference of 512. Select clock 5 to see the error cancel.
3. Choose the two linked example files above and press **Compare pair**. They reproduce the unedited drive with a multiply fault. Try removing the last CSV row. The inspector withholds the entire comparison, even though an earlier sum differs.

| C++ capture | Changed bytes | PE samples differing from original pins | PE samples differing from supplied pins | First expected → observed sum with supplied pins |
|---|---:|---:|---:|---|
| Original | 0 | 0 | 0 | All match |
| Multiply fault | 0 | 4 | 4 | −256 → 256 |
| Changed input | 1 | 9 | 0 | All match |
| Changed input + fault | 1 | 9 | 4 | −254 → 258 |

Each comparison covers 54 post-edge samples. A sample counts once if any of its five fields differs. Both changed runs differ from the original at PE (0,0) on clocks 1–5 and PE (0,1) on clocks 2–5. With the changed pins, only the faulty run has differences, distributed across the six clocks as **0, 1, 2, 1, 0, 0**. Subtracting the two totals would miss the overlap.

## Bring a capture

The steps below use the default fixed schedule. For a longer drive, use [the hold and resume comparison](HOLD_TIMING.md).

The [reader](../examples/masked-import.js) accepts the reduced 3 × 3 mesh with a 2 × 2 active rectangle, depth three, reset and five advances. Use ASCII files up to 8192 bytes each, LF or CRLF and at most one final line ending. File contents stay local.

- Start with the pin file above. Keep the count, controls and valid masks unchanged. Use one space between fields. Edit the last two words on each row for west and north data. Each is lowercase hexadecimal without padding. Lane zero occupies the low byte. Inactive bytes must be zero. An active zero is a valid operand.
- Use the [CSV header](EDGES.md#csv-interface) exactly. Include nine samples per clock in row-major order with zero-based decimal coordinates. Include reset and inactive cells. Valid bits are 0 or 1. Data is signed 8-bit and the sum is signed 32-bit. Unknowns, missing records and out-of-range fields invalidate the pair. In-range nonzero data on an invalid output is a mismatch against zero.
- The reader first validates both files. It advances all cells from the previous edge, forwarding east and south, and checks every field. It separately compares the active input bytes with the original pins. Editing a field clears the previous verdict. A later file choice or manual edit supersedes a pending read.

## Reproduce

Use a C++17 compiler, Make, Python 3 and Node.js 18 or newer from the project root. The last command expects a new file path.

```sh
make masked-check
sed 's/1 1 80 2$/1 1 81 2/' examples/masked-pins.txt > build/changed.txt
build/replay 3 < build/changed.txt > build/changed.csv
python3 -B -m verify.replay 3 build/changed.txt --compare build/changed.csv
python3 -B examples/masked.py --page build/inspector.html
```

The [sweep](../tests/test_masked_import.py) sets each of 12 operand positions to all 256 signed byte values. The C++ packed driver and the matrix probe share the same mesh. Python independently computes prefix sums by wavefront position. The JavaScript checker consumes the C++ records and reconstructs the registers from pins. The 12 unchanged cases agree under both comparisons. Each of the 3,060 edits produces 3–9 differing samples under the fixed comparison and zero under the supplied drive.

Tests also cover 128 full operand sets and 270 single-field changes to the original clean capture. The [Node tests](../tests/masked.cjs) exercise the interface with a simulated document, including delayed file reads. These checks do not establish browser compatibility. They cover software examples only. The viewer cannot authenticate a file, infer a physical cause or tell whether an external capture came from RTL. Other schedules require a separate timing contract.
