# How much history is enough?

[Offline lab](../pause-history.html) · [One-reading baseline](PAUSE_FRONTIER.md) · [Streaming controller](../src/pause_history.hpp) · [Compiler](../examples/pause_frontier.cpp) · [Audit](../examples/pause_history.py)

Two batches can report the same job 18 duration yet need different pauses. **Remembering whether the job 6 report reached 944 clocks** matches the best six-bin history at a local limit of 588 clocks. Tighten the limit to 572 and that bit costs 82 clocks at the full-period peak.

## Reproduce

Extract the ZIP and open `pause-history.html`. Choose **Bit benefit**, then **Bit penalty**. In both cases the job 18 report falls in bin 60. Compare the early reading and the three pause positions. Try **Lose job 6** to see the controller revert to the single-reading decision.

From the project root, with Make, C++17, Python 3.10+ and Node.js 18+:

```sh
make pause-history-check pause-frontier-check
python3 -B examples/pause_history.py
```

The script prints the two switch directions and all four report conditions. Use `--emit` to regenerate the JSON embedded in the page. The checks rebuild the policies, verify that JSON, replay timing and exercise the C++ controller. The searches can take several minutes.

## What the numbers mean

Each batch contains 64 synthetic INT8 matrix jobs. Job 1 has setup delay. The memory calendar starts stationary and changes to moving after any job from 2 to 64. A switch after 64 leaves the first calendar in place. Every schedule pauses for two clocks at three distinct job boundaries. Excess equals elapsed clocks minus the best schedule that knows the launch phase and switch point and can pause after jobs 3–63.

The controller gets two duration reports with independent integer errors from −2 to +2. It has no access to the phase or switch point. It keeps a summary at job 6 and chooses a plan at job 18. Job 19 allows lookup time, so pauses can follow jobs 19–63. This keeps the same pause budget and deadline as the baseline. The extra sensor read has no modeled time cost.

We bound the maximum excess near phases 2,015–2,017, then minimize the maximum over all 2,112 phases. Both peaks include all 63 switch points. With both reports valid, each design covers 3,326,400 phase, switch and error combinations. Equal states and equivalent errors share work.

| Job 6 information | Valid pairs | Distinct plans at 588 | Full peak at 572 | Full peak at 588 |
|---|---:|---:|---:|---:|
| None | 6 | 6 | 1,704 | 1,350 |
| One bit | 12 | 12 | 1,498 | 1,280 |
| Full 16-clock bin | 33 | 30 | 1,416 | 1,280 |

The pairs column counts reachable table entries when both reports arrive. Including separate missing-report actions, the bit and full-bin tables have **21 and 46 entries** respectively. One bit describes the retained decision with a valid input. Missing data requires a validity indicator too. The C++ implementation uses integer keys and maps. These counts do not predict physical area, register count or clock frequency.

## Search and independent lower bound

The [compiler](../examples/pause_frontier.cpp) scores all 14,190 legal triples. It keeps both true durations when merging identical suffixes. Each duration can enter every 16-clock bin reached by adding an allowed error and rounding down. The early bins are 55 through 60. Fixing bin 55 to zero removes equivalent label swaps, leaving 32 binary maps including a constant. For each map, combine compatible losses by maximum, discard triples above the local limit and minimize full-period loss separately in each cell. Bins 59 and 60 mapping to one is a joint winner at both limits. Other mappings tie. The search covers functions of these bins only.

The [forward test](../tests/test_pause_history.py) uses an independent reference and zero report error. Even the full-bin controller must use one triple whenever it sees (57, 55). At phase 2,015 with switches 6, 7, 8 and phase 2,017 with switches 11, 12, 14, the 588-clock limit reduces the candidate count successively to 1,560, 416, 331, 153, 9 and 4. Requiring at most 1,279 excess clocks at (phase, switch) pairs (319, 2), (399, 2) and (73, 6) leaves 2, 1 and 0 triples. Thus 1,280 is a lower bound even before compression. Select **Lower bound** to replay the last case.

## Missing reports and transfer

| Available reports, one-bit design at 588 | Local peak | Full peak |
|---|---:|---:|
| Both | 588 | 1,280 |
| Job 18 only | 588 | 1,350 |
| Job 6 only | 1,106 | 1,236 |
| Neither | 1,128 | 1,260 |

When job 18 is absent the compiler minimizes full-period loss without imposing a local ceiling. That explains the lower full peak and much higher local peak. An unseen combination falls back in order to a known late bin, an early-only plan, then a fixed plan. A mistimed or invalid report raises an error before the stream advances.

We froze the three designs and reversed the calendar order without fitting again. At the 588 setting, full peaks became **1,350, 1,288 and 1,332** in table order. All three local peaks rose to **750**. Select **Local failure** to replay phase 2,017 with moving memory throughout. The one-bit plan takes 57,987 clocks against 57,237. This stress test reuses the two timing tables. It provides no guarantee for other memory systems.

The audit recomputes all 66 policies on the design order, then checks six frozen policies on the reverse order. Six complete batches run through the C++ flight simulator. A separate C++ stream test checks 19,074 report pairs across policies, including out-of-domain bins. The [Node checks](../tests/pause_history.cjs) run 20,736 page replays in a minimal DOM. Results are simulations. RTL, device timing and browser rendering remain outside these checks.
