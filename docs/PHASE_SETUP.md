# What does a retry plan cost?

[Interactive setup sweep](../phase-setup.html) · [Progress rule](PHASE_PROGRESS.md) · [Experiment](../examples/phase_setup.py)

A controller can compute three thresholds before a retry or reuse an earlier plan. Does the cost erase the benefit of probing? Adding the setup delay to a completed trace misses two effects. Old replies can drain during setup, and even a small change in issue time can move a request into a different latency slot.

**Keep the default unchanged.** In the 64-phase sweep, three register writes fit entirely under existing waits. A serial scan plus writes cost 56,792 clocks relative to waiting across 3,072 settings. In a group targeting the first grant, the scan appeared to save 1,864 clocks, yet the controller issued **zero probes**. Waiting with the same setup delay reproduced the entire gain.

## Reproduce

Use a C++17 compiler, Make, Python 3.10+ and Node.js 18+ in the project directory.

```sh
make phase-setup-check
```

The target builds the flight simulator, runs the edge and error tests, verifies all embedded results and checks the controls in Node. Open `phase-setup.html` in a browser. To keep the raw aggregates and paired timelines, run `python3 -B examples/phase_setup.py --json setup.json` with a new filename.

To reproduce the timing reversal after building, run

```sh
python3 -B - <<'PY'
from examples.phase_setup import NEW, READY, Trial
trial = Trial(NEW[1], READY[1], False, 0, 59, (133, 1))
for cost in (0, 7, 8, 25, 26):
    print(cost, trial.measure(cost, 0), trial.measure(cost, 'progress'))
PY
```

Each tuple gives the commit clock, first live grant and probe clock. A probe clock of −1 means the controller never overrode a wait.

## Protocol and costs

The flight option `--phase-setup S` accepts 1 through 256 clocks. Omit it for a warm plan. It requires an accept-only restart learner with the final launch gate, elastic responses and both stale packets discarded before live issue. The optional delay applies to any policy in this configuration so a control can incur exactly the same delay.

If the second cancellation lands at clock B, clocks B+1 through B+S record `phase_setup` in generation 3. The launch gate starts sampling at B+S+1. No matrix read or gate sample occurs during setup. The response port still honors READY and retains held offers. The latency step, reset edges, initial hint and all periodic masks remain anchored to the external clock. The C++ code computes the plan separately. This option models time occupied by setup without simulating a physical programming bus.

| Scenario | Serial setup after the last cancellation |
|---|---|
| Warm | Zero clocks, same layout and thresholds already available |
| Load | Three clocks for three precomputed threshold writes |
| Scan + load | One clock per nonempty tile diagonal, then three writes |

For a tile of height h, width w and inner dimension K the scan visits K + max(h,w) − 1 diagonals. It assumes parallel bank counting within one diagonal. The four shapes cost 15, 27, 33 and 45 clocks respectively. This is a design assumption. The model excludes host preparation time, storage lookup, bus contention and any timing cost of reducing a diagonal. No area or hardware timing has been measured.

## A counterexample to adding setup afterward

The 3×5 by 5×4 job uses the second READY pattern, same-edge evidence and an unregistered slot. The last reset is at 36. Stale replies drain at 41 and 59. The slow phase shifts by one at 133.

| Setup | First live grant | Wait with same setup | Progress | Warm commit + setup | Probe |
|---:|---:|---:|---:|---:|---:|
| 0 | 59 | 957 | 925 | 925 | 571 |
| 7 | 59 | 957 | 925 | 932 | 571 |
| 8 | 61 | 885 | 885 | 933 | None |
| 25 | 75 | 969 | 969 | 950 | None |
| 26 | 79 | 943 | 943 | 951 | None |

Eight setup clocks shift the first grant by only two clocks. It misses the original slow phase. Waiting with that delay also commits at 885, so the apparent 40-clock improvement over warm progress comes from alignment. The later 25-to-26 reversal rules out a monotone search for the best delay. The demo covers 0 through 64 under fixed and moving latency.

## Paired results

Use the [previous grids](PHASE_PROGRESS.md) with identical inputs, hint and two cancellations. The directed grid centers the slow phase on the original first live request. The phase sweep covers all 64 phases with fewer timing combinations. Both use two slot timings and two evidence lags. These are synthetic settings with some overlap between grids.

Each setting runs seven C++ schedules. Waiting, guarded and progress start warm. Waiting and progress also run at each of the two nonzero costs. For each cold progress run, split its savings into the change caused by delaying the waiting control and the additional gain from enabling progress at that same delay. Positive numbers mean earlier commit than warm waiting.

| Group | Jobs | Guarded | Warm progress | Load | Scan alignment | Scan probe effect | Scan total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Directed, fixed | 256 | −448 | −392 | −392 | −1,548 | 0 | −1,548 |
| Directed, moving | 1,024 | 544 | 720 | 720 | 3,412 | 0 | 3,412 |
| All phases, fixed | 1,024 | −106 | −26 | −26 | −18,564 | −30 | −18,594 |
| All phases, moving | 2,048 | 74 | 32 | 32 | −38,196 | −2 | −38,198 |

Across all 4,352 settings, load preserved the first live grant and commit. A scan delayed completion by up to 90 clocks versus warm progress in the phase sweep. The Python calendar predicts each trace row from the operands and external signals. The return audit reconstructs stale arrivals independently. The paired check also compares the reset prefix, both drop times, ordered packets and signed product. Error tests corrupt the setup record, held return and gate sampling, and reject incompatible sensors and out-of-range delays.

## Reuse threshold

For a sequence of R independently started jobs, let C be mean cold savings and W mean warm savings against the chosen reference. The expected cumulative saving is C + (R − 1)W. The first strictly positive result counts the cold job. The demo weights fixed and moving observations separately and compares integer totals before rounding.

For the phase sweep in its original 1:2 fixed-to-moving mix, C = −56,792/3,072 and W = 6/3,072 versus waiting. A scan first comes out ahead at **9,467 jobs**. At 9,466 the numerator is −2 and at 9,467 it is +4. With one-edge-delayed evidence alone, W is zero and the scan never recovers its cost.

This extrapolation assumes a plan survives between jobs with the same shape, tiling, bank mapping and skew, with independent external start conditions. It does not model a queue where one commit determines the next start. A controller that starts jobs back-to-back needs a separate simulation.
