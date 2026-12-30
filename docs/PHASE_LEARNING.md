# Did memory take 25 clocks, or did the receiver wait one clock?

[Open the replay](../retry-modes.html#learning) · [Fixed gate and timing bound](PHASE_WAIT.md) · [ArrayScope](../README.md)

A bank can hold a completed reply while its consumer is busy. If a controller treats every late transfer as slow memory, it can steer later requests into the delay it meant to avoid.

## Reproduce the failure

Download the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open `retry-modes.html` locally. Choose **Learn from replies**. The presets run the same signed 3×3 job with direct slot reuse, repeating READY pattern `11101`, a 64-clock delay at phase 11 and a hint of 11. The immediate schedule commits at edge 535.

1. Select **Misread a held reply**. Request 2 issues at 75 and transfers at 139. This identifies phase 11. Waiting at 139 keeps the next request off that phase.
2. Inspect request 4. Issued at 164, it asserts VALID at 188, exactly 24 clocks later. READY is low. Transfer at 189 fools the age-only control into calling phase 36 slow. It discards its last candidate. Requests 5–8 issue at 203, 267, 331 and 395, all on phase 11. The commit slips to 651.
3. Select **Use READY history**. A held reply is consistent with normal service. The controller retains phase 11, waits at 203 and commits at 495.
4. Change **Apply evidence** to **Next edge**. The information from request 2 arrives too late to block the refill at 139. The commit returns to 535.

For a case where the sensors disagree, select **Ambiguous receipt**. Request 9 issues at 269. Service at either 293 or 294 would transfer at 294. Switch from **Acceptance + READY** to **First VALID** to eliminate phase 13 and see the effect on request 14.

## What the controller knows

The [C++ learner](../src/phase_learner.hpp) starts with three possibilities. For hint H, mask bits 0, 1 and 2 correspond to H−1, H and H+1 modulo 64. One phase has a fixed service time of 25–64 clocks. Every other phase takes 24. Only the memory model knows the actual latency table.

The [issue gate](../src/stream.hpp) observes one live packet at a time on launch three, after two cancelled grants drain. A normal reply removes its issue phase. A slow reply intersects the set with that phase. An ambiguous transfer leaves the set unchanged. The gate defers an eligible request for one clock only if the sole remaining candidate equals the current phase. An empty set disables deferral for the rest of the job.

| Sensor | Evidence at acceptance |
| --- | --- |
| `accept` | Age 24 proves normal service. For a later transfer, an earlier READY edge at age ≥24 without transfer proves slow service. Otherwise both remain possible. |
| `valid` | Capture whether VALID was high at age 24 even if READY was low. This needs access to the offered reply. |
| `naive` | Deliberately faulty control. Every acceptance after age 24 counts as slow. |

Both evidence paths publish at acceptance. A same-edge update allows the reply to affect the next grant immediately. A next-edge update removes that dependency at a potential scheduling cost. This choice is independent of the slot reuse register. The three-bit candidate set and one observation flag per selected sensor describe the algorithm. The simulator also tracks timestamps, history and both sensor flags. These counts do not estimate synthesized area or achievable frequency.

## Compare the schedules

Each row covers 122,880 runs. The grid crosses eight [READY patterns](RETRY_MODES.md), 40 delays, 64 phases, direct and registered reuse and three hint errors (−1, 0, +1). Earlier and later compare the zero-based commit edge against immediate issue. The last column sums the extra clocks relative to the exact phase gate over all runs in a row.

| Evidence | Update | Earlier | Later | Net clocks saved | Waits | Gap to exact |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Age only | Same | 1,542 | 69 | 46,536 | 2,019 | 540,474 |
| Acceptance + READY | Same | 3,481 | 0 | 100,198 | 4,267 | 486,812 |
| First VALID | Same | 3,678 | 0 | 104,890 | 4,603 | 482,120 |
| Acceptance + READY | Next | 3,223 | 0 | 79,792 | 3,919 | 507,218 |
| First VALID | Next | 3,425 | 0 | 84,674 | 4,260 | 502,336 |

The gap matters. Learning costs opportunities even with perfect observations. The zero-loss rows apply only to this finite synthetic grid. With READY `10`, direct reuse, delay 26, true phase 15 and hint 13, the actual phase falls outside the initial set. First VALID with same-edge updates waits at 398 and commits at 457 versus 453 for immediate issue. The set empties after request 14, too late to undo that wait. The learner assumes a stationary table and has no recovery mechanism. There are no HDL simulation, synthesis or device measurements here.

## Run the checks

Use a C++17 compiler, Make, Python 3 and Node.js from the project directory.

```sh
make learn-phase-check
printf '11101 64 11 11\n' | build/phase-wait accept 0
printf '11101 64 11 11\n' | build/phase-wait naive 0
```

Input fields are READY, slow latency, true phase and hint. Each [batch run](../tests/phase_wait.cpp) emits two lines, direct then registered. Read the commit edge, 15 issues, 15 acceptances, 15 post-transfer masks and any deferred issue clocks. For the full simulator, add `--avoid-phase H --learn-phase accept --learn-delay 0` to the [double-reset command](../examples/double_reset.py) with elastic replies, all discards, a fixed 64-entry table and no scripted stalls. Delay 1 selects next-edge updates. Omitting the learning options retains the fixed gate. The JSON includes `learning.masks` and `deferred_issues`.

The [Python oracle](../verify/phase_learning.py) projects the normal service time and the endpoints of the slow interval onto eligible transfer edges. It uses the full READY pattern offline. The online controller uses only observed edges. The [sweep](../examples/learn_phase.py) compares all 614,400 event histories against an independent tile calendar and replays 3,360 complete C++ traces through the bank and arithmetic checks. The [viewer test](../tests/retry_modes.cjs) compares the JavaScript timelines and candidate sets with C++ and exercises controls with a mock DOM. It does not test browser layout. [Directed tests](../tests/test_phase_learning.py) cover wraparound, alternative shapes, malformed options, corrupt evidence, a missing wait and the out-of-range hint.
