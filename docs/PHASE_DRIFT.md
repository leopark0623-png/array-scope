# A controller can hide its own prediction error

[Interactive replay](../phase-drift.html) · [Stationary experiment](PHASE_LEARNING.md) · [Source](../src/phase_learner.hpp) · [ArrayScope](../README.md)

How do you tell that a bank has changed when your issue policy keeps skipping the very phase that could reveal the change? The simulator compares three schedules for the same signed 3×3 product, including two cancelled grants, output stores and the final commit handshake. All numbers are simulated edge indices starting at zero.

## Two identical observations, opposite outcomes

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `phase-drift.html`. Select **Miss the change**. The bank takes 24 clocks except at phase 27, where it takes 64. READY repeats 011 and the slot can be reused immediately. Compare a change at clock 100 against one scheduled after completion.

| Slow phase | Immediate | Restart | Effect of Restart |
| --- | ---: | ---: | ---: |
| Stays at 27 during the job | 649 | 531 | 118 earlier |
| Moves from 27 to 26 | 523 | 531 | 8 later |

The first live request issues at 91. Although service changes at 100, the request keeps its original deadline of 155. The learner concludes that phase 27 is slow. It skips clocks 155 and 475. No later grant samples phase 26 or 27. The [twin test](../tests/test_phase_drift.py) compares the entire C++ trace, output, commit, candidate sets, conflicts and waits across both runs for **each** sensor. They match. Even seeing the first VALID edge cannot distinguish these two histories under this policy. Immediate follows a different path and exposes a difference.

## When a contradiction helps

Choose **Recover at 204**. The hint is 13, READY repeats 10, slot reuse is registered and the slow delay is 63. At clock 100 the slow phase moves to 12.

- Grant 1 issues at 77 on phase 13. Its reply transfers at 140.
- Grant 2 issues at 140 on phase 12. Its reply becomes valid at 203 and transfers at 204. The controller now has evidence against its only remaining candidate.
- **Disable** permanently stops deferring and issues at 204, again on phase 12. It commits at 717.
- **Restart** discards the earlier evidence and applies just the conflicting observation to the initial three candidates. It skips 204, issues at 205 and commits at 555. Switch to **Next edge** to see 597. The delayed update misses the refill at 204.

The [C++ gate](../src/stream.hpp) never receives the change time or direction. The bank selects latency at issue, including the new table on the change edge. A held reply retains its payload and deadline. The three candidate bits represent the hint and its two neighbors, with wraparound. An empty intersection triggers a conflict at acceptance. An observation incompatible with every candidate can leave the gate disabled even after restart. Both policies retain the old mask on the transfer edge if the update is delayed.

Choose **Wait twice** to reproduce a verification error found during development. The old calendar assumed one wait always led to an issue. At 443 the previous mask blocks phase 59. At 444 the updated mask blocks phase 60. The next issue is at 445. Both [event](../examples/phase_wait.py) and [bank](../verify/banking.py) calendars now recheck eligibility after each wait.

## Compare the policies

The wide sweep uses eight [READY patterns](RETRY_MODES.md), 40 delays from 25 through 64, all 64 initial phases, two slot reuse settings, change clocks 100, 188, 203, 300 and 398, and both one-step directions. Each row covers 409,600 pairs with an initially correct hint. The two policies share a sensor and update timing within each pair.

| Sensor | Update | Conflicts¹ | Restart earlier than Disable | Later | Net clocks saved | Restart later than Immediate | Of those, no conflict |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Acceptance + READY | Same edge | 10,351 | 849 | 0 | 34,500 | 3,516 | 939 |
| Acceptance + READY | Next edge | 10,427 | 566 | 0 | 16,120 | 3,407 | 942 |
| First VALID | Same edge | 10,974 | 1,001 | 0 | 37,812 | 3,518 | 940 |
| First VALID | Next edge | 11,098 | 722 | 0 | 19,520 | 3,402 | 941 |

¹ Pairs with at least one contradiction. Net savings sum Disable minus Restart commit clocks. The last two columns compare to a separate immediate-issue calendar. Where no conflict occurs, the test requires both learners to produce identical timelines.

Restart only improved 849 of 409,600 pairs for same-edge READY evidence. The 162-clock example illustrates a mechanism, not a typical speedup. The grid cannot establish guarantees for other jobs, repeated changes or imperfect hints. A same-edge update adds a dependency on the reply path. The simulator assigns no physical clock period, area or power to this choice. No RTL or hardware results are claimed.

## Reproduce

Use C++17, Make, Python 3 and Node.js from the project directory.

```sh
make phase-drift-check
python3 -B examples/phase_drift.py --wide
printf '10 63 13 13 100 -1\n' | build/phase-wait accept 0 restart
printf '10 63 13 13 100 -1\n' | build/phase-wait accept 0 disable
```

The [batch probe](../tests/phase_wait.cpp) takes READY, slow delay, initial phase, hint, change clock and signed phase displacement. Read the **second** line for registered reuse. Each line contains the commit, 15 issues, 15 acceptances, 15 candidate masks, a conflict count, that many conflict clocks and any wait clocks. The full [flight replay](../examples/double_reset.py) uses `--phase-recovery restart` or `disable` with the learning options, all discards and one `--latency-step 100,1` after the second reset. The table index advances by one, so the slow phase moves **back** one. Use shift 63 for the opposite direction. JSON records the policy and conflict edges.

The [default sweep](../examples/phase_drift.py) uses delays 25, 32, 63 and 64. It compares 327,680 C++ learner timelines against Python and runs 4,608 complete trace checks including immediate issue and repeated controls. The wide sweep includes the default grid and compares 3,276,800 learner timelines. The [viewer tests](../tests/phase_drift.cjs) cover every selectable change clock and both sensor and update settings, plus mock DOM interactions. Browser layout is outside these tests.
