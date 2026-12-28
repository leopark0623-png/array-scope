# The right value on the wrong clock

[Open the inspector](../masked.html#holds) · [Capture format](CAPTURE_IMPORT.md) · [ArrayScope](../README.md)

A register can agree with the reference and still change when it should hold. This experiment compares an observed sample with **two** values. The model gives the expected state. The preceding observation tells us whether the register moved during a hold.

![A late valid bit on the all-zero tile](../examples/hold-timing.svg)

## Replay the counterexample

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), open `masked.html` locally and scroll to section 03. All examples are synthetic C++ traces. The viewer operates locally.

1. Select **One clock late**. The requested enable sequence after reset is `1101011`. The CSV comes from a separate run with `1100111`. Both consume the same operands in order. At clock 4 the requested third advance is missing. PE (0,0) shows −251 where the model predicts −243.
2. Select **clock 5**. The advance has now happened, so **Expected → observed** reports no mismatches. Yet **Previous → current** shows −251 → −243 during a hold. Four cells changed. A delayed capture and an incorrect enable can produce the same evidence. The viewer cannot identify the physical cause.
3. Select **Stable but wrong**, then clock 3. An earlier multiply error persists through the hold. The numerical comparison fails, but no register moved. Stability alone cannot establish arithmetic correctness.
4. Select **All zeros · late**. At clock 4, only the two valid bits at PE (1,1) differ. They rise at clock 5. Every operand and sum remains zero. Read the supplied-pin column because the original example has different operands.

## What the checks cover

The [Python sweep](../tests/test_masked_holds.py) enumerates five advances with zero to six holds anywhere after reset, including before the first and after the last advance. There are 924 schedules per operand set. A reset separates each run. Python compares the packed C++ driver and matrix probe with independent dot-product prefixes indexed by the number of advances. The two C++ drivers share their mesh.

The [JavaScript test](../tests/masked-holds.cjs) checks each matching pair, then pairs every drive with every trace reachable by swapping one adjacent hold and advance. Each direction counts separately. Each operand set produces 2,310 early and 2,310 late comparisons. The mismatch lasts exactly one clock. These are deliberately mispaired traces from legal runs.

| Check | Signed tile detected / 4,620 | All zeros detected / 4,620 |
|---|---:|---:|
| Last edge, all fields | 0 | 0 |
| Enabled edges only, all fields | 2,310 | 2,310 |
| Every clock, sum at PE (0,0) | 2,772 | 0 |
| Every clock, all sums | 4,620 | 0 |
| Every clock, valid bits across the mesh | 4,620 | 4,620 |
| Observed movement during holds | 4,620 | 4,620 |

The zero tile isolates protocol timing. The valid pattern changes on each of these five advances, so moving an advance changes at least one valid bit. Longer inner dimensions can have consecutive identical valid patterns. These counts apply only to the tested adjacent exchanges and tile shape. They do not establish general fault coverage, RTL equivalence or hardware performance.

For a longer tile where a different schedule produces an identical CSV, see [the depth-nine comparison](MESH_PHASE.md).

## Check another pair

Select **Allow up to six holds** before comparing a longer pair. The [reader](../examples/masked-import.js) requires 6–12 clocks including a single initial reset, exactly five advances and nine CSV rows per clock. Each hold uses `0 0 2 2 0 0 0 0`. The fifth advance uses empty buses too, but its enable must be one. The advancing lane masks remain 1, 3, 3, 2, 0. The original-operand column uses the supplied timing so that holds do not shift the baseline. Leave the box clear for the strict six-clock format.

From the project root, run the following with a C++17 compiler, Make, Python 3 and Node.js 18 or newer. Use a new output path for the standalone page.

```sh
make masked-check
python3 -B examples/masked.py --page build/holds.html
node tests/masked.cjs build/holds.html
```

The [generator](../examples/masked.py) verifies the stored example records. The [interface tests](../tests/masked.cjs) also inject missing and doubled contributions into the resume sum and reject malformed pins and late unknown values. These tests use a simulated document. Browser rendering and external RTL simulation remain unverified.
