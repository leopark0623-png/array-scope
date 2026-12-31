# A second timestamp improves the mean and leaves the worst case unchanged

[Try the comparison](../phase-gaps.html#paired) · [C++ controller](../src/paired_pause.hpp) · [Compiler](../examples/compile_feedback.cpp) · [Replay](../examples/paired_pause.py) · [Tests](../tests/test_paired_pause.py)

A 64-job matrix workload runs on a synthetic, periodic memory calendar. The controller must spend exactly six idle clocks in three two-clock pauses. It sees job durations in eight-clock bins. How much does a second reading buy?

| Input | Table bytes | Mean extra, accurate | Mean extra, all errors | Worst extra |
|---|---:|---:|---:|---:|
| Fixed, after 17, 32 and 51 | 3 | 817.71 | 817.71 | 1,248 |
| First duration | 39 | 817.16 | 818.17 | 1,234 |
| Second duration | 33 | 786.56 | 790.67 | 1,234 |
| Both durations | 235 | 735.36 | 745.79 | 1,234 |

**Extra** means elapsed model clocks above the best three-pause schedule for that specific start and setup. The reference knows both and can pause immediately after job one. Each mean gives equal weight to all 2,112 phases and both setups. The error sweep additionally weights all 25 integer error pairs in [−2, +2] equally. This is a sensitivity experiment on the training calendar. It makes no assumption about a physical sensor's error distribution.

For accurate readings the paired policy saves 81.80 clocks on average over the first reading alone. It wins 1,841 times, ties 1,410 times and loses 973 times. If storage is tight, the second reading alone beats the first on both averages with a smaller table.

## Reproduce a gain and a loss

Use Make, C++17, Python 3.10+ and Node.js 18+ in the project directory.

```sh
make phase-gaps-check paired-pause-check
python3 -B examples/paired_pause.py --start 1534 --warm
python3 -B examples/paired_pause.py --start 306 --errors -2 2
python3 -B examples/paired_pause.py --emit | diff - src/paired_plans.inc
```

Open the extracted `phase-gaps.html` and select **Compare two readings**. Each preset replays the same starting conditions for every row.

| Example | Actual readings | Errors | First extra | Both extra | Change |
|---|---|---|---:|---:|---:|
| Delayed 1,796 | 930, 962 | 0, 0 | 1,088 | 80 | −1,008 |
| Warm 1,534 | 960, 924 | 0, 0 | 258 | 1,182 | +924 |
| Delayed 306 | 890, 894 | −2, +2 | 288 | 1,212 | +924 |

At 1,796 the first table chooses jobs 12, 35 and 48. The pair selects 8, 11 and 34. Elapsed time drops from 58,472 to 57,464 clocks against an optimum of 57,384. Each pause shifts the memory conditions seen by later jobs. The compiler minimizes the group total subject to a global cap, so it can sacrifice an individual phase. In the third row the second reading crosses from bin 111 to 112 without changing when job two actually finished.

## What the decision costs

The [first-job controller](PAUSE_FEEDBACK.md) can pause after job two. Here all three adaptive policies run jobs one and two back to back and reserve job three for lookup. They can first pause **after job three**. This charges an opportunity cost and assumes the lookup fits within job three. No extra idle clocks are assumed. The compiler reoptimizes both single-reading baselines under this deadline.

Only the reported durations enter the [runtime executable](../examples/paired_pause.cpp). A reading error changes the lookup key only. Job two starts at the true completion phase of job one, always warm. Each subsequent commit advances a counter. The C++ object holds three job indices and one counter in four bytes. Inputs outside 1 through 65,535 are rejected. Unpopulated bins use the fixed triple with no performance guarantee outside the experiment.

For each possible observation the compiler enumerates all 35,990 triples from jobs 3 through 63. It minimizes the maximum excess for each group, takes the largest of those minima as the common cap and minimizes the total at accurate readings under that cap. Scenarios that can reach a group only through error constrain its maximum with zero weight in its nominal total. Ties use the earliest triple.

## Why the ceiling cannot improve here

Bins 110 and 115 accept reported readings 880–887 and 920–927. The allowed independent errors expand the true intervals to 878–889 and 918–929. The resulting cases reduce to 82 distinct suffix states after job one. Each has a known best remaining cost from the [independent C++ oracle](../tests/finite_oracle.cpp).

The Python test tries every legal triple on this one group, stepping through jobs until a witness incurs at least 1,234 extra clocks. **All 35,990 triples have a witness.** A deterministic controller seeing only this pair must pick the same triple throughout the group. The sweep attains the matching upper bound over all 105,600 cases. This argument applies to a single decision with these bins, errors and deadline.

## Storage and validation

A dense 13 × 11 table of three bytes per plan costs 429 bytes. Only 98 pairs are reachable. The [generated table](../src/paired_plans.inc) stores 13 two-byte row masks, 13 one-byte offsets and 98 two-byte codes. Count the set bits below the requested column and add the row offset to locate its code. For pauses after a, b and c the code is

```text
C(a − 3, 1) + C(b − 3, 2) + C(c − 3, 3)
```

Here C counts combinations. Decoding finds the largest admissible term at each step, starting at the right. This saves 194 bytes over the dense table at the cost of bit counting and three binary searches. Byte totals count policy data alone. They exclude code, alignment between tables, fallback constants, sensor capture, batch state and the other policies compiled for comparison.

The tests check all 35,990 decoder inputs, every reachable bin pair, holes and boundary errors. A Python recurrence checks all full-information costs against the C++ oracle. The sweep uses a table of C++ job times verified separately by `phase-gaps-check`. Four selected batches rerun actual C++ jobs for the four candidate policies. [Node tests](../tests/paired_pause.cjs) drive the page scripts with a minimal DOM and compare all reachable pairs with C++. The experiment does not establish browser layout, RTL timing, synthesis area or physical performance.
