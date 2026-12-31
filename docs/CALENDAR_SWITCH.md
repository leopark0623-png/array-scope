# One change inside a batch

[Open the timing lab](../calendar-switch.html) · [C++ sweep](../examples/calendar_switch.cpp) · [Python replay](../examples/calendar_switch.py) · [Earlier two-calendar experiment](PAUSE_TRANSFER.md)

The guarded lookup was compiled for two memory schedules that each last an entire batch. What happens if the slow slot changes behavior **once** between jobs? The same 36-byte table can finish **1,686 clocks above the optimum**, exceeding the earlier 1,248-clock peak. On that input it finishes **504 clocks later than the fixed plan**. These differences use distinct baselines.

## Reproduce

From the project directory, use Make, C++17, Python 3.10+ and Node.js 18+.

```sh
make phase-gaps-check pause-transfer-check calendar-switch-check
python3 -B examples/calendar_switch.py --stationary-first --phase 1484 --cut 1
python3 -B examples/calendar_switch.py --phase 1054 --cut 48
python3 -B examples/calendar_switch.py --stationary-first --phase 2016 --cut 2
python3 -B examples/calendar_switch.py --stationary-first --phase 2016 --cut 64
```

The first two targets regenerate and check the single-job times. The last target uses those tables, replays selected 64-job paths in the C++ flight model and checks the [offline page](../calendar-switch.html). For a browser-free run use `--audit` after building. The `--emit` option exports the page data. Starts are delayed by default. Add `--warm` or `--offsets -2 2` to vary the setup or readings.

## What switches

A job starts with slow read slot 59 in a 64-clock cycle. In moving mode the slot shifts to 60 at local clock 133. In stationary mode it stays at 59. A cut of 48 applies the starting mode through job 48 and the other mode from job 49 onward. A cut of 64 leaves the mode unchanged. External timing continues on the absolute clock. The setup delay applies only to the first job. Jobs do not overlap.

The first two actual durations determine the timing of subsequent work. The controller sees only the reported durations, each with an independent integer error from −2 to +2. It chooses three distinct two-clock pauses after jobs 3 through 63. The compact and guarded [C++ tables](../src/paired_pause.hpp) are frozen. The fixed plan pauses after jobs 17, 32 and 51. The full-information reference knows the cut and may pause after job one.

## Sweep results

There are 63 internal boundaries in each direction, 2,112 initial phases, two setups and 25 offset pairs. This gives **13,305,600 switched cases per policy**. Both unchanged endpoints bring the regression to 13,516,800 per policy. The table excludes unchanged endpoints. Means use accurate readings with equal weight per phase, setup, direction and cut. Counts and maxima include all errors.

| Policy | Mean extra clocks | Peak extra clocks | Cases above 1,248 | Slower than fixed |
|---|---:|---:|---:|---:|
| Compact | 543.03 | 1,686 | 50,556 | 5,225,881 |
| Guarded | 529.67 | 1,686 | 40,610 | 2,807,605 |
| Fixed | 536.06 | 1,398 | 31,775 | 0 |

Guarded has the smallest mean excess here. Fixed has the smallest peak. These are deterministic counts under an equal-weight sweep. They do not predict the probability of a field failure.

### Find the first difference

Open the extracted HTML file and select **Largest loss**. At delayed phase 1,484, stationary memory switches to moving after job one. Job two starts at absolute clock 2,414. With the same pause plan, it takes 930 clocks instead of 888 and commits at 3,343 instead of 3,301. Both reported durations are 930 at zero error. Guarded chooses 11, 40 and 50. It ends after 59,124 clocks, compared with 58,620 for fixed and 57,438 for the optimum.

Select **After job 48**. At delayed phase 1,054, the guarded and fixed plans coincide. Both take 58,696 clocks against 57,358 for the optimum. Job 49 starts at 44,956 and takes 924 clocks instead of 892. Holding the guarded plan constant isolates the effect of changing memory. The first change in job duration can occur later than the cut or never occur. The chart compares job completion edges, so matching durations alone cannot establish identical internal signal traces.

### Separate missing information from decision latency

Choose **Same readings**. Compare a cut of 2 with 64 at delayed phase 2,016, starting stationary. The readings are exactly 932 and 924 either way. A controller committing to one plan after those readings cannot distinguish the futures.

| Future | Full optimum | Optimum with first pause after job 3 or later | Guarded | Best common compromise |
|---|---:|---:|---:|---:|
| Switch after 2 | 57,362 | 57,500 | 58,952 | 57,632 |
| Stay stationary | 58,178 | 58,178 | 58,424 | 58,328 |

The [test](../tests/test_calendar_switch.py) enumerates all 35,990 allowed triples against both futures. Relative to the **same-deadline optima**, the smallest possible maximum excess is 150 clocks. Pausing after 3, 29 and 52 attains it with losses of 132 and 150. This isolates the information cost for this pair. The 138-clock gap between 57,362 and 57,500 is a separate scheduling restriction. The 150-clock lower bound does not explain every loss of the current controller.

## Independent checks and limits

- C++ computes the least remaining time by working backward with job index, absolute phase modulo 2,112 and pauses left. It groups equivalent offset pairs within bins and weights them by multiplicity.
- Python works forward. At the same job, phase and spent budget, the earliest arrival dominates because the remaining timing is periodic and the change depends on job index. It checks all 384 recorded peak witnesses, including the two constant schedules.
- [Node](../tests/calendar_switch.cjs) runs the shipped controls with a minimal DOM, checks the presets and recalculates sweep statistics by iterating all 25 offsets explicitly. It shares the duration tables. Selected tests run the actual [C++ jobs and signed-product checks](../examples/phase_chain.py) for the compact, guarded, fixed and optimal paths.

The switch is indexed by completed job count. A switch triggered by wall time could occur in different jobs for different plans. This model excludes that case, repeated changes, overlapping batches and live replanning. These are synthetic software timings. Browser rendering, RTL timing and physical measurements remain unchecked.
