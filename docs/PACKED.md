# One wrong byte, two possible locations

[ArrayScope](../README.md) · [Interactive replay](../packed.html) · [Compiled experiment](../examples/packed_study.py) · [Reduced input](../examples/packed.txt)

A processing element (PE) forwards −38 when the expected signed byte is 37. Did it receive a bad input, or did the value change inside the array? A second problem arises when shrinking the test. The input contains eight copies of 37. Keeping the same value can lead a reducer to the wrong row.

## Run it locally

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and use the [build tools](../README.md#reproduce-the-experiment). Open [packed.html](../packed.html) for recorded examples. Select **Aligned cuts** and compare **Port fault** with **Link fault**.

```sh
make
python3 -B examples/packed_study.py
./build/arrayscope --resume 1 --trace 1 --inspect 1 --size 3 --cache 2 --bandwidth 3 --stage 9 --delays 1 --path 0,2,3,1 --stalls 1 < examples/packed.txt > build/packed-clean.json
make check
```

The Python command compiles two temporary C++ variants, replays both reduction policies and prints the reduced job and viewer data. The direct CLI runs the unchanged clean model. The last command checks the regenerated files against the repository.

## Compare three builds

The synthetic job runs on a 3 × 3 mesh with two panel slots, nine bytes of staging and three bytes per port transfer. The last tile uses only its upper-left 2 × 2 cells. Both temporary builds complement the same signed byte, using −1 − x. One changes the A value before the port offers it. The other changes the value forwarded into PE (1,1) on an A hit for term 1 of a 2 × 2 tile. Clocks, coordinates and byte lanes start at zero.

| Reduced job | Lane 1 accepted at clock 7 | PE (1,0) at 44 | PE (1,1) at 45 | Incorrect results out of 25 |
| --- | ---: | ---: | ---: | ---: |
| Clean | 37 | 37 | 37 | 0 |
| Port mutation | −38 | −38 | −38 | 4 |
| Link mutation | 37 | 37 | −38 | 0 |

The clean beat carries (−2, 37, 0). The [read checker](../verify/lineage.py) reconstructs the packed panel at first use. A mismatching byte raises `WrongRead` with its acceptance clock, generation, coordinate, expected value and lane. The input fault first reaches an observed register at clock 29. Earlier outputs use the same corrupt row with nonzero factors.

In contrast, the link mutation first appears at clock 45. The B operand there is zero. The accumulator remains −16 in all three builds at that cell. The upstream sample comes from the preceding enabled edge because tokens move one hop per step. The trace narrows the location of a change. Only the controlled source edit establishes the injected cause.

## Why one-index cuts get stuck

| Replay | M × K × N | Blocked clocks | Total clocks | First link mismatch |
| --- | --- | ---: | ---: | ---: |
| Original | 8 × 6 × 8 | 140 | 334 | 170 |
| Single-index cuts | 8 × 6 × 8 | 0 | 218 | 110 |
| Aligned cuts | 5 × 3 × 5 | 0 | 68 | 45 |

Both searches can clear waits. Clearing 140 blocked clocks saves 116 elapsed clocks because 24 were hidden by concurrent work. A single row or column deletion changes the edge geometry. Dropping one reduction term moves the byte to a different lane. Removing three at once preserves alignment. The 218 versus 68 comparison isolates the advantage of the larger edits at zero waits. These are simulation lengths for different test cases, not gains in matrix throughput.

The [reducer](../verify/shrink.py) tracks original indices while deleting rows, reduction terms and columns. In the short case both output axes retain indices 0, 1, 2, 3 and 7. The original A[7,1] × B[1,7] becomes A[4,1] × B[1,4]. Offset 7 becomes 4 in packed A, still lane 1. B remains at offset 3, lane 0. For multi-cell or packed cases the signature includes both original coordinates, physical PE, both lanes, wrong fields, mismatching operand bytes, hit and prefetch flags for the changed operand, and final output agreement.

A tile receives its new rank when the first surviving output from the old traversal maps to it. Scripts retain their ordinal prefixes. A cut needing more beats than the available script is skipped. The reducer tries a tile strip or a port-width group before individual indices. It replays every accepted edit and repeats the last case to check stability. The result is local to these edits and their order.

## Limits and regression coverage

The reducer accepts one uninterrupted job, up to 16 tiles, K up to 8, mesh edges 1–4, beat widths 1–16 bytes and at most 90,000 scripted waits. The [original scalar experiment](REDUCTION.md) retains its prior signature. The reducer requires an active operand error. It does not reduce reset sequences or wrong input captures.

[Tests](../tests/test_packed.py) exercise 48 seeded configurations, repeated values, lane changes, edge crops and malformed parameters. A separate replacement case cancels a held three-byte offer at reset and checks that the new job's third lane is attributed to generation 1. Partial fills discarded before use are outside the panel comparison. All data comes from software simulation. No RTL equivalence, physical performance or measured fault rate follows from these tests.
