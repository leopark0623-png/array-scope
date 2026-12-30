# How much can a memory scheduler trust its hint?

[Interactive comparison](../phase-drift.html#hint) · [Frozen rule](PHASE_POLICY.md) · [C++ observation logic](../src/phase_learner.hpp) · [ArrayScope](../README.md)

The previous scheduler could issue a real request instead of waiting for a predicted slow bank slot. Its calibration always supplied the correct initial phase. This experiment changes that assumption and keeps the classifier fixed.

**The guard helped when hints were often wrong.** Across 135,168 synthetic jobs with same-edge evidence and three equally frequent hint offsets, the original rule cost 1,188 clocks in total relative to waiting. Requiring evidence from the first transfer saved 300. That is about 0.0022 clocks per job over waiting. Many jobs have no probe opportunity.

## Replay a decision

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), open `phase-drift.html` and select **Imperfect hints**. With **Same edge**, move the error slider from 20% to 60% to 95%. The preferred policy changes from Adaptive to Guarded to Wait. Select **Guard blocks both** below the chart to see a 40-clock loss avoided and a 40-clock gain missed.

The guard checks the **first live request after two cancellations**. It must issue at the hinted phase. At least one READY edge at or after normal service age 24 must pass without a transfer before acceptance. A busy receiver can delay acceptance even on a fast bank, so age alone cannot confirm slow service. The C++ learner latches one extra Boolean using its existing READY history and first-update marker. The rule can first fire after four grants, when the first transfer is already visible under either evidence delay. No extra memory request is sent.

A failed check vetoes the first-wait override for the entire job. No new decision occurs at the second wait. Both modes use acceptance timing, the three-candidate learner and restart on contradictory evidence. The guard cannot see the actual starting phase, shift clock or direction.

## Why even a confirmed hint can fail

Use **Guard allows both**. The hint is 51, slow service takes 61 clocks, READY repeats 111110110110100111 and reuse is direct. Both runs have identical issue, acceptance and READY histories up to the decision. The first request at 51 transfers at 112. Both rules issue at 435.

| Hidden bank history | Wait commit | Guarded commit | Saved |
| --- | ---: | ---: | ---: |
| 51 moves to 52 at 97 | 529 | 489 | +40 |
| 50 moves to 51 at 35 | 489 | 525 | −36 |

The second bank has already moved by the time the first live request issues. Seeing slow service at 51 cannot establish whether the change happened before or after that request. The guard confirms a past observation, and the prediction can still be wrong. The [test](../tests/test_phase_hint.py) checks the prefixes for exact equality.

## Separate the cost of each error

The [sweep](../examples/phase_hint.py) uses eight new periodic READY masks of lengths 12 through 19, slow latencies 27, 38, 53 and 61, all 64 initial phases and both reuse modes. Each configuration has a stationary control and ten adjacent shifts at 35, 97, 176, 258 or 375 in either direction. Service is selected at issue. The offset is the supplied hint minus the original slow phase modulo 64. After a shift the actual slow phase can leave the three-candidate window.

Each row contains 45,056 jobs. Savings sum the baseline commit index minus the policy commit index at equal evidence lag. Positive is earlier. The fixed column is the guarded contribution from 4,096 stationary jobs within that row.

| Lag | Offset | Adaptive probes | Guarded probes | Adaptive saved | Guarded saved | Fixed saved |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | −1 | 101 | 7 | −1,168 | −120 | 0 |
| 0 | 0 | 212 | 59 | 1,060 | 540 | −120 |
| 0 | +1 | 76 | 7 | −1,080 | −120 | 0 |
| 1 | −1 | 70 | 1 | −752 | −12 | 0 |
| 1 | 0 | 91 | 9 | 580 | 68 | −12 |
| 1 | +1 | 42 | 1 | −616 | −12 | 0 |

With current evidence, 166 jobs finished later under Adaptive and 19 under Guarded. The worst loss dropped from 40 clocks to 36. Wins also dropped from 131 to 41. With delayed evidence the largest losses were 36 and 12. Each comparison uses its own waiting baseline.

Let *q* be the probability of an erroneous hint, split equally between directions, with the conditional timing mix unchanged. Expected savings per 45,056 jobs at zero lag are 1,060 − 2,184*q* for Adaptive and 540 − 660*q* for Guarded. The guard beats Adaptive above 520/1,524 (34.1%) and falls behind waiting above 540/660 (81.8%). These thresholds depend on the sampled mix. The live scheduler never receives *q*.

The [prefix analysis](PHASE_POLICY.md#how-much-can-the-history-reveal) groups observations across offsets. At zero lag, 151 of 232 distinct first-wait histories contain both wins and losses for a forced probe. With hindsight, permitting separate choices for each job would save 11,926 clocks. Requiring identical choices on identical prefixes lowers the empirical ceiling to 3,434. At lag one, 148 of 230 histories have both signs and the ceilings are 12,180 and 3,802. These upper bounds cover any first-wait choice and use labels after the run.

## Does the rule transfer to a different shape?

The [directed test](../examples/phase_shapes.py) aligns the slow phase and hint with the first live grant. This deliberately exercises confirmation. It uses both evidence delays, both reuse settings, the same masks and delays, and either no shift or a shift at 97 in either direction. Each shape has 384 cases. Both probing policies agree on this set.

| M × K × N | Live grants | Probes | Earlier | Later | Saved | Fixed saved | Worst loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 × 4 × 3 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| 4 × 3 × 4 | 16 | 25 | 8 | 8 | 24 | −212 | 36 |
| 5 × 3 × 3 | 23 | 5 | 3 | 2 | 14 | −24 | 12 |
| 3 × 4 × 5 | 29 | 12 | 2 | 4 | −12 | −40 | 14 |

The classifier was fitted on 15 grants. It declines after 16 prior grants and cannot adapt to longer tails. The 29-grant loss and the fixed-bank costs argue against enabling this policy by default.

## Verification

Run from the project directory with Make, C++17, Python 3 and Node.js.

```sh
make phase-hint-check
```

The flight option is `--probe-wait guarded` with `--learn-phase accept` and `--phase-recovery restart` on the [double-cancellation configuration](PHASE_PROBE.md). The JSON marker distinguishes a vetoed decision from a job without an opportunity.

- Compare 811,008 C++ timelines against the Python calendar. Select between wait and forced issue using only the truncated baseline history. Audit the chart against the measured simulation totals.
- Check 2,928 complete traces including all three policies whenever Adaptive probes, plus boundary cases. Separately replay 4,608 full traces on four additional shapes and check products against direct integer multiplication.
- Compare packet identity by tile, target diagonal and payload. During elastic refill on a MAC edge, the trace step describes the consuming diagonal and the new grant targets the next one. Full trace checks retain the original step.
- Check both replay pairs against C++ and all 202 slider settings in a simulated DOM. Browser rendering, external RTL simulation, synthesis and physical timing remain unverified.
