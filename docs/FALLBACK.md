# When two valid reports miss the table

[Explore the seven futures](../fallback-map.html) · [Controller and search](../examples/late_feedback.cpp) · [Independent checks](../tests/test_fallback.py) · [Original feedback model](CAUSAL_FEEDBACK.md)

A schedule tuned for one launch can see unfamiliar timings at another. The [adaptive controller](CAUSAL_FEEDBACK.md) reused its missing-data plan on every lookup miss. In a sweep of 2,111 other launch phases, that choice cost up to **1,658 extra clocks**. Changing only 17 keys brings the peak to **1,570**. The guard is opt-in. The original controller remains available for comparison.

## Replay the failure

From the project root, use Make, a C++17 compiler, Python 3.10+ and Node.js 18+.

```sh
make late-feedback-check
python3 -B - <<'PY'
from examples.late_feedback import ROOT, source, table, stationary
import subprocess
data = source((table(),stationary()))
for mode in ['--adaptive','--guarded','--fallback-search','--fallback-audit']:
    records = '924 36116 0 -1\n964 35800 0 -1\n' if mode in ('--adaptive','--guarded') else ''
    subprocess.run([ROOT/'build/late-feedback',mode],input=data+records,text=True,check=True)
PY
```

The first two fields are job 33 duration and elapsed time through job 39. The last two give the requested sample job and its duration. Use `0 -1` when no extra sample is requested. Each output lists the jobs after which the controller pauses.

| Launch phase | Switches | Reports | Original excess | Guarded excess |
|---:|---:|---:|---:|---:|
| 36 | 57, 63 | 924 and 36,116 | 1,658 | 1,526 |
| 36 | 42, 46 | 924 and 36,116 | 1,348 | 1,570 |
| 996 | 37, 49 | 964 and 35,800 | 444 | 838 |

The first two batches look identical to the controller. A better peak can still make a particular batch slower. The third row shows the largest increase, 394 clocks. The tests replay both policies on these cases and one more witness, checking each job duration against the C++ flight simulator.

## How the guard was chosen

Each batch consists of 64 synthetic INT8 jobs. Memory switches from moving to stationary after job a and back after job b. Setup applies to job 1. Each of three distinct pauses costs two clocks. Excess is elapsed time minus the best schedule that knows both switches and can pause after jobs 3–63. Its reference cost is computed by backward dynamic programming.

Keep the pause after job 20. Divide both reports by 16, rounding down. Preserve the original 74 entries, including their optional reads and handling of missing reports. For two present reports with an unseen key, commit both remaining pauses at job 39.

| Duration bin | Elapsed bins | Pause after jobs |
|---:|---|---|
| 57 | 2252 or 2254–2257 | 20, 47, 55 |
| 60 | 2237–2248 | 20, 41, 43 |
| Other misses | Including (57,2253) | 20, 40, 51 |

The sweep includes 990 pairs with 19 ≤ a < b ≤ 63 at each of 2,112 phases. Integer errors of −2 through +2 clocks apply independently to each reading. The first two readings affect only their bins, so trying every intersected bin covers the full error range. The optional third read is checked at every error value.

1. For each of the 365 unseen keys, enumerate all 276 pairs of pause positions from 40 through 63. Cache the cost after the last pause by job and memory phase. The best single replacement across all misses pauses after 43 and 57 and peaks at 1,608.
2. Taking each key's best peak and then the maximum gives 1,570. The old default exceeds that ceiling on exactly 17 keys. Each of those must change to reach the ceiling. The hole at (57,2253) never occurs in this sweep.
3. Share a replacement within each affected duration bin. Among feasible pairs minimize the largest increase relative to the old default, then total excess over compatible batch and key combinations. This needs two rules and no extra sensor. Counting a batch once per possible key here differs from the final evaluation.

The search prints key count, ceiling and best common peak and positions. Each required row shows both bins and the old peak. Each replacement row gives the duration bin, two positions, largest penalty and change in summed excess over key exposures.

## Why 1,569 fails

Open the extracted `fallback-map.html` and switch between the two budgets. At phase 74, seven futures have the same exact readings of 924 and 36,078. Each individually admits less than 1,570 clocks of excess. **Zero** common plans meet 1,569. **Fifteen** meet 1,570 on these seven cases. The full sweep establishes that the chosen guard meets the same bound everywhere in the late-switch grid.

The [map generator](../examples/fallback_map.py) uses Python elapsed-time state sets and forward replay. Run `python3 -B examples/fallback_map.py` to regenerate the JSON. Tests compare all 1,932 entries with the embedded data. The lower bound assumes the first pause at 20 and no further observation on misses after job 39. A different sensing policy could change it.

## What improved and what did not

These figures use the worst allowed errors separately for each policy and batch, with all requested readings present. Each batch has equal weight. The guard was selected on this same finite grid.

| Batches | Count | Better / equal / worse | Original peak | Guarded peak |
|---|---:|---:|---:|---:|
| Phase 2,017, late switches | 990 | 0 / 990 / 0 | 710 | 710 |
| All other phases, late switches | 2,089,890 | 29,697 / 2,046,927 / 13,266 | 1,658 | 1,570 |
| Phase 2,017, first switch after jobs 2–18 | 901 | 0 / 901 / 0 | 1,188 | 1,188 |

Across the other phases, mean excess falls from 686.85 to 684.84 clocks and the nearest-rank 99th percentile from 1,350 to 1,312. At least one unseen key is possible in 1,612,069 batches. The mean gain is small because most batches keep their old schedule.

The audit prints set, count, wins, ties, losses and batches with a possible miss. Next come two groups of peak, phase, a and b, then total and 99th percentile for each policy, then maximum increase and its phase, a and b. Zero increase uses a zero witness.

These are model results. They exclude implementation delay beyond the existing one-job decision allowance, RTL timing, resource utilization and hardware measurements. The early-switch check covers only one phase. No guarantee is made for missing reports, other calendars or larger errors.
