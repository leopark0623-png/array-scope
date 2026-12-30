# When a held request meets reset

[ArrayScope](../README.md) · [Open the offline replay](../launch-restart.html) · [Gate contract](LAUNCH_GATE.md) · [Python checker](../examples/launch_restart.py)

Which request reaches memory when reset coincides with READY? The simulator gives reset priority. It discards the held request and starts the same replacement job again. Memory keeps its position in the periodic schedule. Restarting every pin at phase zero makes the replay easier to implement, but it can change the first response sample and even the length of the launch sequence.

## Reproduce the boundary case

Extract the project ZIP and open `launch-restart.html`. Select read pattern **10**, reply pattern **00101** and reset edge **6**. The page holds 40 synthetic C++ replays. It runs offline. To regenerate and compare them, run `make launch-restart-check` with C++17, make, Python 3 and Node.js. To inspect one trace directly, run this from the project directory.

```sh
make build/flight
printf '1 2 1\n1 1\n2 3\n1 2 1\n4 5\n6 7\n' | build/flight \
  --resume 1 --trace 1 --order snake --banks 2 --bandwidth 2 --copy-width 2 \
  --size 2 --response elastic --response-ready 00101 --reset-at 0 --replace 1 \
  --sum-guard 13 --return-path tagged --latency 1,1,5 --check-inputs 3 \
  --start-mask 3 --decision-delay 2 --lookup-gaps 1,0 --register-read 1 \
  --read-bypass 1 --read-ready 10 --write-ready 001 --commit-ready 01 \
  --launch-resets 6
```

The original dot product would be 5. The replacement computes 4 × 6 + 5 × 7 = 59. Clocks are zero-based. A read offer has VALID high. Acceptance additionally requires READY high and reset low.

| Edge | C++ action | Why it matters |
|---|---|---|
| 0 | Abort the original | The replacement owns the next generation. |
| 1–4 | Observe read low, sample reply high, decide twice | The high reply ends the tree at its first sample. |
| 5 | Offer bytes 04 05 | Read READY is low, so no bytes transfer. |
| 6 | Reset | READY is high, but reset cancels the offer. |
| 7–12 | Observe read low, sample reply low, wait, sample low, decide twice | The low reply at edge 8 takes the longer branch. |
| 13–14 | Offer, then accept | The accepted bytes belong to generation 2. |
| 31 | Commit | The only visible result is 59. |

Without the extra reset, the offer and acceptance occur at 5 and 6. Adding six to those timestamps predicts 11 and 12. The actual pair is **13 and 14**. A fresh simulation with rotated periodic inputs reproduces the complete suffix, including the commit. Setting `--launch-resets 7` instead must return input error 2 because edge 6 already transferred data.

## What the checker covers

The [C++ scheduler](../src/stream.hpp) opens an output transaction before observing the pins. This lets a reset during lookup use the same cancellation path as a reset during a held read. The gate starts over with no sample history. The input monitor keeps the replacement operands and updates the earliest legal source time. An interrupted request contributes blocked clocks but no accepted bytes.

The checker uses two comparisons. First it runs the independent elapsed-time gate model until the first acceptance, checking every reset, sample, held payload and handshake. Second it starts a fresh C++ job with each input rotated by the last reset time modulo that input's period. The inputs are read, reply, write and commit READY plus the latency table. It translates clock and generation labels, then compares every subsequent trace row, mesh samples, accounting, publication and the final matrix. Python integer matrix multiplication supplies the numerical reference. The fresh run shares scheduler logic with the interrupted run, so the suffix comparison alone cannot detect a bug common to both.

| Synthetic test | Result |
|---|---|
| Single extra reset at every legal edge for eight pin pairs | 40 matched, including 4 after a blocked offer. Shifting the original timing alone was wrong in 28 cases. |
| Three consecutive extra resets across all 26 masks, three read modes and both read phases | 926 matched on a signed 3 × 3 workload with clipped edge tiles. The first interruption hit 52 read samples, 220 reply samples, 160 lookups, 260 decisions and 234 load edges. |
| Irregular histories, seed 237, one to six extra resets | 512 matched. The comparison also passed with the preceding flight binary as the fresh-run reference. |

For the last comparison, build `build/flight` from the preceding revision separately and run `python3 -B examples/launch_restart.py --extended --baseline /path/to/previous/flight`. The regular target uses the current binary for both runs. [Negative tests](../tests/test_launch_restart.py) change a held payload, a reset handshake and a reply timestamp. They also check malformed schedules and the 32-reset limit.

## Scope

`--launch-resets` accepts 1 to 32 strictly increasing positive absolute edges, separated by commas, with the existing traced start-mask mode and initial reset at zero. Each extra reset must precede or coincide with the first acceptance of its current attempt. There is one replacement input, retried across all launches. The JSON keeps `reset_at` at zero and lists the additional clocks separately. The existing tagged two-credit reset list is a different mode.

This boundary avoids pending memory responses. Interrupting after acceptance requires an explicit policy for returning data and stale generations. These tests cover the software model. They provide no HDL simulation, physical measurements or synthesis results.
