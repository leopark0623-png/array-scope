# A one-clock launch error

[Open the phase atlas](../launch-window.html) · [Original decision lab](PAUSE_REVISION.md) · [Compiler](../examples/pause_revision.cpp) · [Stress sweep](../examples/launch_window.py)

Moving a batch one clock earlier exposed a failure in the original scheduler. Can a single replacement policy handle an unknown launch offset of −1, 0 or +1 clock? **Yes for this window.** Its worst excess falls from 1,452 to 572 clocks. Over the entire period, the worst excess rises from 1,590 to 1,704. Use the phase atlas to see both outcomes.

## Reproduce

Extract the project ZIP and open `launch-window.html` locally. The page recomputes the known-cut optimum for the selected case. The map summarizes a precomputed sweep. For a fresh build use C++17, Make, Python 3.10+ with the standard library and Node.js 18+ in the project root.

```sh
make pause-revision-check launch-window-check
python3 -B examples/launch_window.py --phase 2015 --cut 15 --error 0
python3 -B examples/launch_window.py --phase 300 --cut 2 --error -2
```

The CLI replays the two controllers' chosen plans through the C++ flight simulator. Use `--emit` to regenerate the embedded data or `--audit` to compare it with the checked-in page. The full checks include exhaustive searches and may take several minutes.

## Same budget, different information

Each batch runs 64 synthetic matrix jobs serially. The memory calendar starts stationary and switches to moving after job 2 through 63, or stays stationary for all 64. Setup delay applies to job 1 only. Gaps consume two clocks each. Every plan places exactly three after distinct jobs from 3 to 63. The reference chooses the best such plan for **each** phase and cut. Excess equals elapsed clocks minus that reference. All values below are maxima of excess, so the policies can peak on different inputs.

The compiler now accepts `--adjacent`. It pools the centre phase and its two neighbours modulo 2,112, keeping separate reference times for 189 phase/cut combinations. No phase or cut is passed to the [runtime controller](../src/pause_revision.hpp). One observation has integer error from −2 through +2 clocks and uses 16-clock bins. All decisions through the observation job remain locked. The following job supplies lookup time.

We chose the lowest training peak across 61 possible observation jobs, breaking ties in favour of the earliest. Jobs 18 and 23 tie at 572. Reusing job 15 with a newly optimized shared policy would give 746. The winning plan spends no gaps before the reading. If the reading is missing or outside the calibrated bins, the fallback is the best single plan for the same three phases, with gaps after 26, 45 and 50. The original controller reads job 15 after spending a gap at job 5.

| Launch phase | Original | Shared | Single plan |
|---|---:|---:|---:|
| 2,015 | 1,452 | 572 | 746 |
| 2,016 | 546 | 552 | 744 |
| 2,017 | 1,230 | 544 | 726 |
| All 2,112 phases | 1,590 | 1,704 | 1,442 |

The shared policy gives up six clocks at the nominal launch. Compared with the single plan optimized on the same three phases, it reduces the window peak by 174 clocks. A known bound on launch uncertainty matters when choosing which policy to use.

## Why 2,112 launches collapse to 228 states

There is no possible gap or change of calendar before the second commit. Let *s* be the elapsed time of those two jobs and *p* the launch phase. Job 3 begins at phase `(p + s) % 2112`. The controllers ignore the first two durations. From job 3 onward, two launches with the same phase, cut and error have identical decisions and elapsed suffixes by induction. The known-cut optimum has the same suffix choices too. The initial time cancels in excess, although total elapsed times may differ.

Phases 2,014 and 2,018 were excluded from optimization. They lead to states 1,684 and 1,760, already represented by 2,017 and 2,016. Counting those as independent evidence of transfer would be misleading. Of 228 states, three cover 58 launches including the three calibration launches. The remaining 225 cover 2,054 launches.

| Launches | Lower shared peak | Equal | Higher | Shared unseen reports |
|---|---:|---:|---:|---:|
| Same three states | 44 | 0 | 14 | 0 |
| Other states | 1,418 | 235 | 401 | 1,064 |

The experiment weights each state by its launch count, for 2,112 × 63 × 5 = 665,280 cases per controller. Unseen reports count individual cases. The other columns count launches, comparing each controller's own peak. These are exhaustive model counts, with no probability assumption.

## Replay the tradeoff

- **One clock early** selects phase 2,015, cut 15 and zero error. The same input takes 58,953 clocks with the original policy and 57,971 with the shared policy. The optimum is 57,501. The new excess here is 470. The 572-clock window peak occurs on a different case.
- **Nearby failure** selects phase 2,013, cut 16 and error +2. Report 944 selects bin 59, giving 1,280 extra clocks. A familiar reading can conceal a different state.
- **Worst transfer** selects phase 300, cut 2 and error −2. Report 962 selects gaps 26, 30 and 63. Elapsed time reaches 59,108 against 57,404. A fallback triggered only by unseen bins cannot correct this failure.
- **Unseen reading** selects phase 862, cut 13 and error −2. Report 908 falls outside the table. The fallback finishes in 58,186 clocks.

## Independent checks and limits

The C++ compiler enumerates 35,990 schedules over 189 worlds, storing 6,802,110 integer scores. The [Python test](../tests/test_launch_window.py) evaluates cached uninterrupted segments independently. For job 18 it rules out a 571-clock bound by finding, for each possible locked prefix, at least one bin where every compatible suffix violates that bound on some reachable input. Singleton prefixes have only one complete plan to reject.

Python computes suffix optima backward. [Node](../tests/launch_window.cjs) executes the page's forward search and checks peaks, witnesses and fallback counts on all 228 states. Selected examples also run the flight model with signed product checks. The sweep uses shared single-job tables. A change driven by wall time, overlapping batches or a controller that reads the first two durations would require a new state argument. There is no hardware timing, RTL equivalence or physical measurement claim.
