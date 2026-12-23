# When does observing memory traffic pay off?

**A positive mean can hide a slowdown on most inputs.** Over 16 short jobs, allowing up to two observations saves 0.895 clocks on average with independently varying stalls. Yet 89.1% of those intervals cost more than immediate issue. A few large wins outweigh many small losses. Keep the observer off by default if extra latency on individual intervals is unacceptable.

![Mean savings by observation budget under independent and repeated stalls](../examples/epoch.svg)

## Experiment

An interval contains N useful jobs. Each is the same [four-term signed INT8 fixture](FILTER.md) with two read credits and a fresh stream. The memory flight pattern and its alignment stay constant within the interval. Resetting the stream does not reset the external controller. The caller must invalidate prior evidence **before** any job whose continuity is unknown.

Every job can issue immediately or pause for one clock at startup. The [C++ gate](../src/phase_epoch.hpp) receives only a continuity flag, permission to observe and the completed observation of a greedy job. It never trains on an intentionally delayed job. The [driver](../tests/epoch.cpp) runs the selected schedule and the immediate baseline on identical inputs, checking −31,826 in both. Observation uses the [two-bit live listener](LIVE.md) with tracing disabled. A recorded trace remains the regression reference. We charge a hypothetical fixed fee of one clock per observed job after simulation. This fee does not shift the local phase or READY word.

The caller enables observation for the first K jobs, with K less than N. Once the decision is conclusive the observer switches off. Every job, including each observed job, counts toward runtime. The baseline issues immediately without observing. A second comparator knows the phase from the start and pauses only in phases where the pause can help and cannot hurt. It saves 2.964 clocks on average over 16 jobs without paying a fee. It has no advance knowledge of stalls.

## Three states between jobs

The single-job filter still tracks 27 candidates. The reference intersects their masks across all observed jobs. The compressed implementation remembers only one of three states between jobs.

| State | Evidence | Next action |
|---|---|---|
| Observe | A potential gain and a possible loss both remain | Issue immediately, observing only if enabled |
| Bypass | No remaining phase has a guaranteed non-losing pause with a possible gain | Issue immediately without observing |
| Pause | At least one such phase remains and none can lose | Delay one clock without observing |

The useful set is 412, 414, 422 and 424. Three other phases always tie and give no reason to delay. The [independent checker](../verify/epoch.py) derives these sets from paired cycle histograms and enumerates the 73 complete observation classes over all 24-bit words. Starting with the full mask, it intersects every reachable mask with every class having a common member. This gives **74 reachable masks and 838 compatible transitions**. For each transition, the state derived from the intersection matches the reduced rule, which discards earlier inconclusive observations.

This finite check extends to any number of compatible observations by induction. It depends on the fixture. For example, two mixed sets containing the same useful candidate and distinct losing alternatives could resolve together. The tests inject exactly this counterexample and require the reduction to fail. The three states describe persistent decisions only. They exclude the per-job observer, interface checks and the caller's budget counter. No gate count or area reduction is inferred.

## How the receiver changes the result

Weight each phase equally. READY can vary at clocks 8 through 31 and stays high elsewhere. In **fresh** intervals each job independently ranges over all 24-bit words. In **repeat** intervals one word is used throughout. These are synthetic input weights.

| Observation cap K | Fresh mean saved | Repeat mean saved | Fresh slower | Repeat slower |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0% | 0% |
| 1 | 0.374 | 0.591 | 92.70% | 96.04% |
| 2 | 0.895 | 0.476 | 89.08% | 96.04% |
| 15 | 1.339 | −1.021 | 85.47% | 96.04% |

Entries include fees in clocks per 16-job interval. Among the [16 fixed caps](../examples/epoch_budget.csv), K = 2 maximizes the smaller of the two mean savings. This criterion offers no guarantee on individual inputs. With fresh words and K = N − 1, the mean first turns positive at nine jobs. When the same word repeats, an inconclusive observation stays inconclusive. Observing once breaks even by 11 jobs, while continuing through N − 1 loses on average throughout the [2–32 job sweep](../examples/epoch_cost.csv).

### Reproduce the arithmetic

For each phase, let m be the fraction of words still mixed after one observation. Let g be the mean saving of the phase-aware comparator per job. With fresh words the chance of reaching observation i is m raised to i − 1. A useful phase resolves on this attempt with conditional probability 1 − m and then saves g on each of N − i jobs. Sum these weighted savings and subtract the expected number of observations. For phases outside the useful set g is zero.

Repeated stalls require the **joint** distribution of evidence and gain. In each useful phase one losing rival survives every mixed observation. The [phase table](../examples/epoch_phases.csv) names that rival. The generator checks this property, then advances the true greedy stream, rival greedy stream and true paused stream on shared READY bits. It verifies both the mixed count and gain histogram against the separate searches. Only words that resolve the first observation can provide savings on subsequent jobs.

The [risk table](../examples/epoch_risk.csv) comes from integer counts. For fresh words, condition on the first decisive observation and convolve the remaining independent gain histograms. Charge the full budget on unresolved paths. For repeated words, evaluate each joint outcome once. The resulting mean must match the separate rational cost calculation before rounding. These counts cover 27 × 2^(24N) fresh inputs or 27 × 2^24 repeated inputs by state merging.

### Direct C++ checks

The [replay panel](../examples/epoch_direct.csv) uses all 256 eight-bit prefixes, followed by ones, across 27 phases. Repeat the prefix or add 73 modulo 256 on each job. This second sequence is deterministic and differs from the independent model. Each of six settings runs 6,912 intervals of 16 jobs, for **663,552 scheduled jobs** plus their immediate baselines. The Python reference compares each action, observation mask and both runtimes. With repeated prefixes, reducing the cap from 15 to 2 keeps gross savings at 10,770 clocks and cuts observations from 15,312 to 7,512. The net result changes from −4,542 to +3,258 clocks across 6,912 intervals. Even then, 6,568 intervals lose time.

Two full-width repeating examples in the [tests](../tests/test_epoch.py) explain the asymmetry. In phase 414, eleven ones followed by thirteen zeros permit 15 clocks of savings on each subsequent job. The first job costs one observation, so the net saving is 224 clocks. Six zeros followed by eighteen ones leave the decision unresolved and cost the entire observation budget.

## Run locally

Use C++17 and Python 3.10 or later from the project directory.

```sh
make build/epoch build/phase-filter
printf '0 1 414 00000011 1 1 414 1 1 0 414 1 0 0 241 110100011100000000000000\n' | build/epoch
python3 -B -m unittest discover -s tests -p test_epoch.py
python3 -B examples/epoch_study.py --check
```

One input line starts a new stream. Each group supplies continuity, observation enable, flight pattern and READY prefix. Each output group reports action (O, B or P), observed mask or zero, baseline clocks and selected clocks before fees. The example yields

```text
O 76546048 26 26 O 1048576 23 23 P 0 23 21 B 0 19 19
```

The two observations cost exactly the two clocks saved on job three. Job four clears history. Changing its first flag to 1 falsely promises continuity and makes it take 36 clocks instead of 19. There is no automatic detection of an unannounced change.

The experiment estimates schedule costs for isolated reset jobs. It excludes overlapped streams, measured memory traffic, observer implementation latency, RTL equivalence, timing closure and energy.
