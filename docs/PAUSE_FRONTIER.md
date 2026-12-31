# What changes at 588 clocks?

[Offline experiment](../pause-frontier.html) · [Previous launch sweep](LAUNCH_WINDOW.md) · [C++ compiler](../examples/pause_frontier.cpp) · [Independent tests](../tests/test_pause_frontier.py)

A controller tuned for three nearby launches had a blind spot at phase 300. Could a different schedule keep the same local guarantee and avoid that loss? With one noisy reading at job 18 and all pauses still available, **no**. But allowing 16 more clocks at the local peak reduces the full-period peak by 354 clocks (20.8%). The percentage describes worst excess over a reference schedule. It does not measure throughput.

## Reproduce the decision

Extract the project ZIP and open `pause-frontier.html`. Choose **962 · outside**, then alternate **587 clocks** and **588 clocks**. Try **962 · inside** with the same two limits. The first limit still selects a policy with a local peak of 572. The slider sets an upper bound, so the controller only changes at a step in the graph.

Use C++17, Make, Python 3.10+ and Node.js 18+ in the project root.

```sh
make pause-frontier-check
python3 -B examples/pause_frontier.py --limit 587 --phase 300 --cut 2 --error -2
python3 -B examples/pause_frontier.py --limit 588 --phase 300 --cut 2 --error -2
python3 -B examples/pause_frontier.py --limit 588 --phase 762 --width 1
python3 -B examples/pause_frontier.py --missing
```

These runs use 64 synthetic INT8 matrix jobs with setup delay on the first job. A stationary memory calendar changes to a moving one after job 2 in the examples below. Each reading is two clocks low. Each plan inserts two idle clocks after each of three distinct jobs.

| Phase | Report | Local limit | Pause after jobs | Elapsed | Best with advance knowledge | Excess |
|---:|---:|---:|---|---:|---:|---:|
| 2,016 | 962 | 587 | 26, 30, 63 | 58,052 | 57,500 | 552 |
| 2,016 | 962 | 588 | 26, 29, 33 | 58,088 | 57,500 | 588 |
| 300 | 962 | 587 | 26, 30, 63 | 59,108 | 57,404 | 1,704 |
| 300 | 962 | 588 | 26, 29, 33 | 58,510 | 57,404 | 1,106 |
| 762 | 922 | 588 | 24, 35, 51 | 58,622 | 57,272 | 1,350 |

The table uses 16-clock bins. Phase 300 saves 598 clocks, but phase 762 now sets the maximum. At phase 2,016 this particular case costs 36 extra clocks. Different cases set the local maxima.

## Cost of a guarantee

The reference knows the start phase and switch point and can pause after jobs 3 through 63. The controller sees only the duration of job 18 or 23 plus an integer error from −2 to +2. It divides that report by the bin width and rounds down. The next job runs during lookup, so the first possible pause is after that job. No earlier pauses or later revisions are allowed.

For each policy we consider 2,112 starts, 63 switch points (after jobs 2 through 64, including no change), and five errors. The local window contains phases 2,015 through 2,017. Both objectives use the same synthetic design data. This is an optimization over a finite calendar with **no held-out evaluation**.

| Local peak, job 18 and width 16 | 572 | 588 | 638 | 660 | 744 | 812 | 818 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lowest full-period peak | 1,704 | 1,350 | 1,280 | 1,248 | 1,206 | 1,162 | 1,156 |

At a local limit of 588, waiting until job 23 gives 1,422. With job 18, widths 16, 8 and 1 require 6, 11 and 60 reachable table entries respectively and all achieve 1,350. At 638, width 8 improves the full peak to 1,248. The entry counts describe logical storage only. A missing report uses the fixed plan that minimizes the full peak. For job 18 this gives pauses after 20, 35 and 54, with peaks of 1,128 locally and 1,260 overall. **The local guarantee requires a valid report.**

## Why finer bins cannot remove the first step

A single identical report forces a single decision, even at one-clock resolution. The [forward enumeration](../tests/test_pause_frontier.py) keeps distinct elapsed times and computes its own reference. It then filters all 14,190 triples drawn from jobs 19 through 63.

* **Report 962, limit 587.** For (phase, switch) pairs (2016, 2), (2016, 3), (2016, 17) and (2017, 2), successive constraints leave 27, 8, 7 and finally one triple. That triple incurs 1,704 excess clocks at (300, 2). The same lower bound applies to any tighter feasible limit.
* **Report 922, limit 588.** Eleven switches at phase 2,015 leave 12 triples. Requiring at most 1,349 clocks of excess after switch 2 at phases 70, 762 and 1,133 leaves 2, 1 and then zero. A peak below 1,350 is impossible.

Each test checks that every listed case can actually produce the shared report. The policies above attain both lower bounds. A controller with another reading or a pause before observation has a different set of choices.

## How to check the search

After two jobs, the 2,112 launches reduce to 228 distinct phases. The elapsed prefix cancels against the reference. For each switch the compiler solves the reference backwards and caches the remaining cost without pauses. It merges equal sample durations and equal next phases while keeping the worst prefix difference separately for each objective. It scores triples by extending uninterrupted runs and looking up the final tail.

A bin must cover every duration that can reach it under the allowed errors. For a given local ceiling, choose the smallest full-period peak independently in each bin, breaking ties by local peak and then triple order. The maximum across bins is optimal because each bin needs its own feasible action. Sweep attainable ceilings and retain only strict improvements. The compiler replays each retained policy through [PauseRevision](../src/pause_revision.hpp).

The [Python audit](../examples/pause_frontier.py) rebuilds all embedded curves and independently replays the seven job 18, width 16 policies without suffix merging. The tests also replay four full batches through the C++ flight simulator. The [Node test](../tests/pause_frontier.cjs) checks page logic with a minimal DOM. There is no hardware timing, synthesis or RTL result in this experiment.
