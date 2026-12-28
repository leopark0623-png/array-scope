# Which tile left this trace?

[ArrayScope](../README.md) · [Interactive replay](../tile-origin.html) · [C++ job](../tests/tile_origin.cpp) · [Decoder](../verify/tile_origin.py) · [Campaign](../examples/tile_origin.py)

A trace buffer returns one reset-aligned frame. Its tile number is missing. Even when the [byte monitor](WRITE_CAPTURE.md) identifies both delayed cells in a 4 × 4 mesh, the same local coordinates can refer to six different places in the output matrix.

## Reproduce the ambiguity

Extract the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `tile-origin.html`. Choose **Two late writes**. At local clock 3 the sample changes from AF to A5. The two local cells are (0,0) and (1,1). With no tag, six completed tiles fit the entire frame.

| Mode | First byte | Remaining fourteen bytes in hex | Explanations |
| --- | --- | --- | ---: |
| No tag | 00 | 09 56 A5 6C 6C 90 6C 96 56 A0 00 00 00 00 | 6 |
| Binary rank | 02 | 09 56 A5 6C 6C 90 6C 96 56 A0 00 00 00 00 | 1 |
| Protected rank | 19 | 09 56 A5 6C 6C 90 6C 96 56 A0 00 00 00 00 | 1 |

The protected recording points to attempt 2, tile 1, output cells (0,4) and (1,5). Now select **Bad reset bit**. An ordinary rank of 02 becomes 03. That could be a clean frame from tile 3 or any of three damaged frames. With protection, 19 becomes 18 and only one explanation survives. The decoder receives the bytes and mode alone.

## What was tested

The [scheduler](../src/model.hpp) supplies twelve row-major output tiles for a signed 14 × 4 matrix times a 4 × 11 matrix. The test driver reuses one mesh across a job. It cancels and retries tiles 0 and 7, yielding 14 attempts over 210 sampled clocks. Each attempt begins with a clear. For a completed h × w tile, use the first h + w + 2 enabled clocks in `11110111111000` and turn surplus enables into holds. At the right and bottom edges the active rectangles shrink to 4 × 3, 2 × 4 or 2 × 3. The two cancelled attempts use `11110111100001`, stopping after nine advances. Neither retires. This is an imposed mesh test schedule. Memory transfers and their timing are outside this experiment.

The inputs use zero-based indices, A[i,k] = 2(4i+k) − 55 and B[k,j] = 43 − 2(11k+j). All products are odd. Ranks start at zero within each shape and increment at each start, including retries. The encoder needs no advance notice of a cancellation.

Each frame has either no fault, one flipped recording bit anywhere, or one or two active writes delayed together by one clock. Pending writes catch up even during a hold. A clear discards pending work. For each candidate frame the decoder predicts all samples from the known schedule, checks the number of changed clocks, then matches the observed difference to a bit flip or a possible write set. It reports every compatible attempt and cause, including global coordinates.

| Unique attempt and cause | No tag | Binary rank | Protected rank | Cases |
| --- | ---: | ---: | ---: | ---: |
| Clean | 1 | 3 | 14 | 14 |
| Recorder bit flip | 120 | 1,650 | 1,680 | 1,680 |
| Delayed writes | 65 | 3,442 | 3,442 | 3,442 |
| **Total** | **186** | **5,095** | **5,136** | **5,136** |

The write tests cover 742 singles and 2,700 simultaneous pairs. Ambiguity counts cases with multiple valid answers, not incorrect guesses. These counts are exhaustive for this workload and fault model. They are not probabilities.

## Why six reset bits suffice

On a clear the ordinary sum byte is zero. XOR the rank code into that byte only, leaving the frame length at 15 bytes. The low three rank bits select masks 07, 19 and 2A in hexadecimal. XOR the selected masks to generate one of eight codes. Their minimum pairwise bit distance is three. This costs rank state and encoding logic, with no additional sample or trace lane. The encoder must stay synchronized with the job across mesh clears.

The five distinct clean frame bodies differ at **five or more byte positions**. One incident changes at most one sample. Even allowing one change to each of two different bodies cannot make them equal. This permits tag reuse between shapes. Within an identical body, the three-bit minimum distance separates every pair of reset codes even with one flipped bit. The original byte monitor distinguishes incidents in the remaining samples.

Six variable positions are also necessary when only the reset byte can change. The six completed full tiles share one body. To tolerate one reset-bit error their codes need pairwise distance at least three. Suppose five positions sufficed. Extending each code with an even-parity bit gives six positions and minimum distance at least four. The 15 pairs would need total distance at least 60. Each position contributes at most 3 × 3 = 9 across six codes, hence at most 54 in total. This contradiction excludes five positions under the stated constraint.

## Reset failure that the test catches

Select **Interrupted drain**. On the last clock of an aborted attempt the chosen writes are still pending. The following reset must cancel them. The [negative test](../tests/test_tile_origin.py) compiles a temporary C++ variant that omits only that cancellation. One product delayed at job clock 14 survives reset at 15. The first retry step at 16 reports 1B instead of 09. The raw state checker stops there. This persistent fault is outside the single-incident decoder contract.

## Run locally

Use a C++17 compiler, Make, Python 3.10+ and Node.js 18+. Choose an unused directory for example files.

```sh
make tile-origin-check write-capture-check
python3 -B examples/tile_origin.py --example build/origin
python3 -B -m verify.tile_origin build/origin/protected-clean.bin
python3 -B -m verify.tile_origin build/origin/raw-write.bin --mode raw
python3 -B -m verify.tile_origin build/origin/protected-write.bin
```

Each file contains exactly 15 bytes, starting with reset. Exit 0 means uniquely clean. The last two commands intentionally exit 1 for ambiguous or faulty data. Unexplained frames also exit 1. Malformed files exit 2. The CLI assumes this exact job and the supplied encoding mode.

The driver replays the full job for each injected write fault. It compares every other clock against its clean register trace and checks all 154 retired entries. Python verifies the clean trace against both the unmodified probe and [dot-product prefixes](../verify/edges.py), checks the changed links, counts and sums against the expected state, recomputes the bytes and checks the final matrix. The campaign groups actual recordings by byte equality and compares every group with decoder candidates. The [UI test](../tests/tile_origin.cjs) exercises all three modes with a simulated DOM.

**Boundary of the claim.** A two-bit reset error can turn 19 into 1A, just one bit from 1E. The decoder then identifies the wrong attempt. This method assumes alignment, known controls, reliable tag generation, odd products and a single incident. It does not handle dropped samples, arbitrary inputs or multiple errors. These are software simulations without RTL or hardware measurements.
