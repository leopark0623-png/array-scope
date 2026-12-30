# When should a long job override a wait?

[Open the paired trace offline](../phase-progress.html) · [Prior rule](PHASE_HINT.md) · [Reproduction script](../examples/phase_progress.py)

The [guarded controller](../src/phase_learner.hpp) learned its decision table on a job with 15 live bank grants. It never probes with 16 or more prior grants. A larger matrix can reach that cutoff halfway through its work. Does replacing the absolute count with a fraction help?

**Keep the current default.** Progress recovered opportunities on long jobs but exposed short jobs to delays. On four new shapes it saved 328 clocks relative to waiting, versus 96 for guarded, across 1,280 targeted settings. Sweeping the initial phase on a separate grid reduced progress to just three probes in 3,072 jobs. Neither grid estimates a deployment distribution.

## Reproduce

From the project directory, use a C++17 compiler, Make, Python 3.10+ and Node.js 18+.

```sh
make phase-progress-check
```

This builds the flight simulator, runs unit and negative tests, checks 5,888 settings against the page and exercises the offline controls in Node. Open `phase-progress.html` locally. To export fresh data, run `python3 -B examples/phase_progress.py --json study.json` with a new filename.

For the two cases at clock 571, after building the simulator, run

```sh
python3 -B - <<'PY'
from examples.phase_progress import replay, NEW, READY, STABLE
for motion in (STABLE, (133, 1)):
    for r in replay(NEW[1], READY[1], False, 0, 59, motion):
        print(motion, r.get('probe_wait', 'wait'), r['transaction']['commit_cycle'])
PY
```

## What the controller can see

The optional flight setting `--probe-wait progress` retains the accept-only sensor, restart on conflict, first-transfer confirmation and frozen table from `guarded`. The earliest predicted wait consumes the only decision, including a veto. A probe issues the ordinary packet immediately. No speculative read is added.

1. Before retry, enumerate diagonals of each clipped tile. For each side and bank, count the lanes requesting that port. One lane per port can issue per grant. The maximum depth across both sides gives the grants for that diagonal. Sum these depths to get the plan N. Drain-only clocks contribute zero. Skew affects the bank mapping.
2. Only the final generation increments the completed count C. With one live packet outstanding, every earlier grant has retired at a decision. The issue count is known even when the latest response evidence is delayed by one clock.
3. Compare C against three precomputed thresholds `ceil(i*N/4)` for i from 1 to 3. The number reached equals `floor(4*C/N)`. All other table inputs are unchanged. If the first response is still hidden, the controller cannot use its confirmation.
4. The JSON record reports `planned`, `prior`, `bucket`, `decision` and `clock`. With no decision the last four are −1. A veto records the decision but leaves the probe clock at −1.

A possible implementation for a maximum of 42 grants needs a six-bit count and three six-bit thresholds, or 24 bits plus three comparisons and a small encoder. A saturating absolute count through 16 would need five bits. This is an illustrative storage budget for the decision inputs, excluding shared evidence, plan generation, loading, debug records and timing closure. The C++ host computes thresholds outside the simulated clock count. There is no synthesized area, frequency or energy result.

## A decision with opposite outcomes

Multiply 3×5 by 5×4 with 32 planned grants. The first 19 response pairs match. At clock 571, phase 59, the two runs of each controller have identical trace rows through that edge. The absolute rule vetoes. Progress reaches bucket 2 and issues packet 20. The controller cannot observe the hidden shift directly.

| Slow phase | Guarded issue → take | Progress issue → take | Guarded commit | Progress commit | Clocks saved by progress |
|---|---|---|---:|---:|---:|
| 59 throughout | 572 → 596 | 571 → 630 | 925 | 951 | −26 |
| 59 → 60 at clock 133 | 572 → 631 | 571 → 596 | 957 | 925 | +32 |

Acceptance depends on READY as well as service. Subsequent transfers and the commit gate absorb part of the delay. A difference in packet age alone does not predict the final gain.

## Controlled comparisons

Each setting runs waiting with restart, guarded and progress on the same signed synthetic operands and two cancelled requests. Both slot timings and evidence lags 0 and 1 are covered. Positive totals below mean earlier commit than waiting, summed over jobs. Wins and losses compare progress **directly to guarded**. The last column is the largest single progress penalty **against waiting**.

| Grid | Lag | Phase | Jobs | Guarded saved | Progress saved | Wins / losses | Worst |
|---|---:|---|---:|---:|---:|---:|---:|
| Pilot | 0 | Fixed | 256 | −154 | −636 | 4 / 23 | 38 |
| Pilot | 0 | Moving | 512 | 174 | 660 | 27 / 4 | 0 |
| Pilot | 1 | Fixed | 256 | −122 | −488 | 2 / 20 | 36 |
| Pilot | 1 | Moving | 512 | 128 | 472 | 23 / 1 | 0 |
| New shapes | 0 | Fixed | 128 | −292 | −274 | 11 / 14 | 30 |
| New shapes | 0 | Moving | 512 | 338 | 468 | 27 / 20 | 0 |
| New shapes | 1 | Fixed | 128 | −156 | −118 | 7 / 6 | 28 |
| New shapes | 1 | Moving | 512 | 206 | 252 | 12 / 11 | 0 |
| Phase sweep | 0 | Fixed | 512 | −70 | −26 | 2 / 1 | 26 |
| Phase sweep | 0 | Moving | 1,024 | 38 | 32 | 2 / 2 | 0 |
| Phase sweep | 1 | Fixed | 512 | −36 | 0 | 1 / 0 | 0 |
| Phase sweep | 1 | Moving | 1,024 | 36 | 0 | 0 / 1 | 0 |

- **Pilot** reuses the four prior shapes and eight READY masks. The slow phase starts on the first live grant and either stays fixed or shifts by one in either direction at clock 97. On the 29-grant job, guarded loses 12 clocks in aggregate and progress loses 64.
- **New shapes** use (M,K,N) of (2,5,3), (3,5,4), (4,4,5) and (5,6,4), giving 20, 32, 30 and 42 grants. Four fresh masks and delays of 31, 42, 50 and 59 clocks are crossed with fixed service or either shift at 133 or 317. The initial phase again targets the first live grant. Four moving settings per fixed one favor probing. With equal weight for fixed and moving groups the average progress saving would be negative.
- **Phase sweep** uses one mask per new shape, slow delay 59 and either no shift or ±1 at 133. It varies all 64 phases, keeping the initial hint correct. Its masks and delays are a subset of the directed study. The counts describe settings, including overlapping cases across grids.

## Cross-checks and limits

Python transposes per-bank queues and counts nonempty rounds, then uses integer division for the bucket. The independent calendar checks full clock rows, history, reset accounting and publication. A second check slices the wait-only prefix and compares the chosen run against the complete waiting or forced-first trace after stripping the policy label. Tests cover all 16 skew combinations on clipped tiles, mesh sizes from 1 to 16, malformed configuration and corrupted records.

The sweep assumes a 2×2 mesh with four banks per side, single-packet elastic issue, periodic READY, ordinary latency 24 and at most one phase shift. Planning would need revision if arbitration, retries or concurrent readers could change the number of grants. These are software simulations. No RTL simulator, device measurements or end-to-end host costs are included.
