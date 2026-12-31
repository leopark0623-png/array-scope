# A timing bit separates two identical reports

[Open the timing lab after extraction](../window-pair.html) · [C++ controller](../examples/late_feedback.cpp) · [Python tests](../tests/test_window_pair.py) · [Previous guard](FALLBACK.md)

A memory change early in a batch can disappear from the timing reports used to choose its last two pauses. Recording whether one earlier interval falls in a narrow range reduces the early-switch peak from **1,714 to 1,524 clocks**. The overall peak across both early and late switches falls from **1,714 to 1,570**. Only 272 of 3,993,792 batches improve. This policy targets rare delays.

## Reproduce

From the project root with Make, C++17, Python 3.10+ and Node.js 18+:

```sh
make late-feedback-check
python3 -B - <<'PY'
import subprocess
from examples.late_feedback import ROOT, source, table, stationary
prefix = source((table(),stationary()))
for mode,records in [
    ('--guarded','924 35966 0 -1\n'),
    ('--windowed','924 35966 26868 0 -1\n924 35966 26688 0 -1\n924 35966 -1 0 -1\n'),
    ('--window-audit','')]:
    subprocess.run([ROOT/'build/late-feedback',mode],input=prefix+records,text=True,check=True)
PY
```

The original plan is 20 / 40 / 51. The three new rows return 20 / 43 / 57, 20 / 40 / 51 and 20 / 40 / 51. Replay prints the jobs after which each two-clock pause occurs. The new record order is job 33 duration, elapsed time through job 39, jobs 7–35 interval, optional sample job and optional duration. The controller receives the interval at job 35, before the job 39 decision. Use −1 for a missing reading and 0 for no sample request.

## A collision even with precise reports

Each batch runs 64 synthetic INT8 matrix jobs. The memory calendar is moving through job a, stationary through job b, then moving again. Setup applies only to the first job. Excess is elapsed time minus the minimum for that same batch with advance knowledge and three pauses after distinct jobs in 3–63.

| Batch | Phase | a, b | Job 33 | Elapsed at 39 | Interval | Original excess | With bit |
|---|---:|---|---:|---:|---:|---:|---:|
| A | 1,962 | 6, 7 | 924 | 35,966 | 26,868 | 1,714 | 1,288 |
| B | 146 | 37, 39 | 924 | 35,966 | 26,688 | 668 | 668 |

In the lab, select jobs 6, 35 and 39 to see the elapsed times converge. Set A's budget to 1,570. A controller using only the two original readings must choose the same plan for both histories. Fix the first pause at 20 and commit the remaining two at job 39, choosing from jobs 40–63. Of 276 plans, 149 meet A's budget. The best of those for B costs 866 clocks of excess, **198 more** than B's original 668. Even unquantized readings cannot distinguish these cases. This argument does not cover controllers that observe more signals or defer the decision.

The [data generator](../examples/window_pair.py) uses forward simulation and Python sets of reachable elapsed times. Run `python3 -B examples/window_pair.py` to rebuild the embedded JSON. The tests compare every displayed cost with this calculation, then check selected traces against the C++ flight simulator.

## What the bit costs

Start a timer immediately after job 6 and sample it on completion of job 35. Include the two-clock pause after job 20. Retain a 1 for measured values from 26,840 through 26,871 inclusive. The simplified sensor model assigns one independent bounded error to the whole interval. A pair of separately noisy timestamps could exceed that bound.

At job 39, floor-divide each original reading by 16. Keep every existing table hit, optional duration request and missing-report rule. On a miss, change the previous plan only if the bit is set and the bins are in this table.

| Job 33 bin | Elapsed bins |
|---:|---|
| 57 | 2241–2243, 2246–2249, 2253 |
| 60 | 2249–2251 |

The [late-switch search](FALLBACK.md) never encountered (57,2253). It occurs at phase 1,868 with switches after jobs 6 and 7. The old plan there costs 1,714 clocks of excess.

These 11 keys account for all exposures over 1,570 in the previous controller. For those exposures the true interval ranges from 26,844 to 26,868. Expand by two clocks on each side and round outward to eight-clock bin boundaries. This yields the 32-clock window above. The window endpoints came from exploring timing intervals on this grid. They have no claimed optimality on other workloads.

The audit finds 296 batches where at least one allowed reading can activate the rule. For each, it tests all 276 continuations against the old plan on that triggering key. Thirty-one common plans keep each such cost at or below its previous value and at most 1,570. The lowest peak among them is 1,288 at 43 / 57. Non-triggering readings can still dominate a batch, so the full audit recomputes both policies' worst cases. At phase 1,703 with switches 2 and 7, the elapsed bin can be 2251 or 2252. Only the first triggers, leaving the batch maximum at 1,378.

Only the classification bit needs to survive from job 35 to job 39. A timer, comparison logic and access to completion signals are also required. The model assumes these do not stall the accelerator. No hardware area, timing or energy figures have been measured.

## Validation and limits

All 2,112 starting phases and 1,891 switch pairs with 2 ≤ a < b ≤ 63 are included. For each batch, maximize each policy's excess over independent integer errors from −2 to +2 clocks with readings present. The first two readings affect only their bins, so every intersected bin is tried. The audit tests all five interval errors where the bit can matter and all five optional duration errors where requested.

| Set | Batches | Improved | Worse | Previous peak | New peak |
|---|---:|---:|---:|---:|---:|
| Phase 2,017, a ≥ 19 | 990 | 0 | 0 | 710 | 710 |
| Other phases, a ≥ 19 | 2,089,890 | 64 | 0 | 1,570 | 1,570 |
| Phase 2,017, a < 19 | 901 | 0 | 0 | 1,188 | 1,188 |
| Other phases, a < 19 | 1,902,011 | 208 | 0 | 1,714 | 1,524 |

The first four audit rows use the [previous format](FALLBACK.md) with the guarded and windowed controllers. The fit row gives candidate batches, feasible plans, minimum peak and selected pair. The peaks row separates original table hits (1,452) from misses (1,714) and lists the interval extrema for violations. The paths row counts eligible batch and bin combinations, then improved and worsened outcomes across their five interval errors. Violation counts are per key and may overlap.

The aggregate 99th percentile within each row is unchanged. At phase 1,956 with switches 2 and 4, the interval is 26,836 and the new early peak remains 1,524. Missing interval data restores the previous controller. A +4 clock bias can push A out of the window and restore its 1,714 excess. At phase 1,663 with switches 38 and 61 and a −2 clock elapsed error, that same bias increases excess from 770 to 1,146. Both failures are regression tests.

This is a finite synthetic evaluation on the same grid used for selection. It does not establish robustness to unrelated memory patterns, larger errors or physical timer overhead.
