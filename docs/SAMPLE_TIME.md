# When to sample a batch

[Offline timing lab](../sample-time.html) · [Original controller](PAUSE_HISTORY.md) · [C++ search](../examples/pause_frontier.cpp) · [Independent replay](../examples/sample_time.py) · [Tests](../tests/test_sample_time.py)

The previous controller missed its local target when memory timing changed in the opposite direction. Could the same one-bit threshold still work? **Yes, if we move the first reading from job 6 to job 11 and fit the schedules to both directions.** The worst local excess falls from 750 to 588 clocks. The full-period maximum stays at 1,288. The controller still tests whether the first report reached 944 clocks.

## Try it

Open `sample-time.html` from the extracted project. Compare job 6 and job 11 in the chart. Then switch the replay from **Original local failure** to **Two switches**. To see identical reports in both runs, set the second error to −2 in the first run and +2 in the second, leaving the first error at +2.

Use C++17, Make, Python 3.10+ and Node.js 18+ from the project root.

```sh
make sample-time-check
make pause-history-check pause-frontier-check
python3 -B examples/sample_time.py
```

The script prints the timing sweep, the four report availability cases and witnesses for the two-switch test. Use `--emit` to rebuild the embedded dataset. Each invocation searches all 15 observation times and can take several minutes.

## Compare like with like

Each batch runs 64 synthetic INT8 matrix jobs with setup on job 1. A stationary or moving memory calendar changes to the other after any job from 2 to 64, including no change. Each plan inserts three two-clock pauses. Excess is elapsed time minus the best plan that knows the start and switch in advance and can pause after jobs 3–63. The local window covers phases 2,015–2,017. Full-period results cover all 2,112 phases including that window.

The controller reads one duration at a chosen job from 3 to 17 and another at job 18. Each report has independent integer error of up to two clocks. Reports are divided by 16 and rounded down. The first bin can be retained or compressed to one bit. The controller has no access to phase or switch direction. Job 19 allows one job for lookup, so pauses can follow jobs 19–63. Sensor cost is outside the model.

| First reading and objective | Valid table entries | All entries with fallbacks | Local peak | Full peak |
|---|---:|---:|---:|---:|
| 6, original bit trained on one direction | 12 | 21 | 750 | 1,288 |
| 6, full bin with minimum local peak | 35 | 48 | 612 | 1,806 |
| 11, one bit with local limit 588 | 11 | 20 | 588 | 1,288 |
| 11, full bin with local limit 588 | 30 | 43 | 588 | 1,156 |
| 15, one bit with minimum local peak | 12 | 21 | 552 | 1,740 |

The last four designs use both directions during fitting. Both reports arrive for the peak columns. The counts describe logical entries, not silicon area. The job 15 decision sets its bit for bins 57–60. It favors local performance at substantial full-period cost. Jobs 11 and 13 tie for the best one-bit full peak at the 588 limit. Job 11 also gives the lowest full-bin peak under that limit.

## Why retiming matters

* **Waiting alone cannot explain the original failure.** At phase 2,017 with moving memory throughout, the reference takes 57,237 clocks. The original plan takes 57,987. Even with the late deadline, pauses after 19, 24 and 61 give 57,453 clocks when the case is known. The job 11 bit policy takes 57,723 without that knowledge.
* **Refitting job 6 cannot reach 588.** Four local cases can produce the same two noisy reports, 886 and 890, even before binning. The forward test filters all 14,190 pause triples against a 611-clock ceiling. Successive constraints leave 145, 8, 2 and zero candidates. No encoding of those two reports can fix this collision.
* **The job 11 full-bin result is tight.** Fourteen cases share bin pair (55, 55). No triple satisfies both a 588 local limit and a 1,155 full limit. The compiler attains 1,156. For job 15, two cases sharing (55, 60) rule out a local limit of 551. The [finite certificates](../tests/test_sample_time.py) use a separate forward reference over elapsed times.

## Missing reports and a second switch

Each availability pattern has its own schedule table. The compiler minimizes local loss for the missing-report patterns and breaks ties by full-period loss. This keeps a lost reading from ruling out an otherwise feasible two-report design. With job 11 compressed to one bit, the peak pairs (local, full) are (612, 1,806) without the first report, (754, 1,584) without the second and (812, 1,680) without both.

We froze the schedules and changed calendars twice, after jobs (8, 16), (16, 32) or (24, 48), starting in both directions. The job 11 bit policy reaches **1,116 local and 1,344 full**. The job 11 full-bin policy also reaches 1,116 locally. Extra storage alone does not resolve this failure.

| Phase 2,017 with reports 962 and 886 | Plan | Elapsed | Reference | Excess |
|---|---|---:|---:|---:|
| Moving throughout | 19, 24, 45 | 57,723 | 57,237 | 486 |
| Moving, stationary after 16, moving again after 32 | 19, 24, 45 | 58,615 | 57,499 | 1,116 |

The controller cannot distinguish the two runs at its deadline. This is a counterexample to transferring the fitted performance bound. It does not prove that a different plan cannot improve both.

## Checks and scope

The compiler combines worst losses for equal duration pairs across both directions, groups all compatible errors, and checks 32 binary maps up to label exchange plus full bins. Each table cell chooses its best feasible triple independently. Python replays the five featured designs on the original job rows with an independent reference. The C++ stream tests cover the 15 sample positions, mistimed readings, missing reports and bin boundaries. Six complete batches run through the flight simulator. Node checks the page logic in a minimal DOM. These are synthetic model results. The experiment does not measure hardware timing or verify RTL.
