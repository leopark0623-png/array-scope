# Sharing a return port under a deadline

[Open the offline comparison](../burst.html) · [CSV](../examples/burst.csv) · [Single-copy control](ECHO.md) · [ArrayScope](../README.md)

**Can a read wait less even when the job takes just as long?** Select **Shorter wait**. One signed dot product needs 32 reads. The first reply transfers at edge 18. Nine copies of that packet become eligible at 19. Each must first appear by edge 34, before the receiver loses the ability to identify it reliably.

| Arbitration | Peak original wait | Last copy first appears | Clocks through commit |
|---|---:|---:|---:|
| Batch | 9 | 27 | 62 |
| Alternate | — | 35 predicted, outside bound | — |
| Deadline-aware | 4 | 34 | 62 |

Batch uses the next nine transfers for copies. Read 2 is due at 19 and waits until 28. Alternating would give eight turns to originals before the ninth copy, one too many. The deadline-aware policy gives seven turns, then sends the last two copies back to back. The worst wait moves to read 9. Both successful traces include a single idle opportunity due to address reuse restrictions. Saving five clocks of peak wait gives no throughput gain here.

## Run it

Use a C++17 compiler, Make, Python 3 and Node.js. From the extracted project directory run

```sh
make build/arrayscope
python3 -B examples/burst_study.py --check
python3 -B examples/burst_study.py --capture 1 9 slack > build/burst.json
python3 -B -m unittest discover -s tests -p test_burst.py -v
node tests/burst.cjs
```

Open **burst.html** locally. The controls select clocks per service opportunity and extra copies. The [driver](../examples/burst_study.py) uses the same [32 signed operand pairs](../examples/guard_study.py) for every run. To reproduce the missed deadline, run `python3 -B examples/burst_study.py --capture 1 9 alternate`. Expect exit code 2 with no trace.

## Model

On an [echo run](ECHO.md), add `--echo-count 2..16` and optionally `--echo-policy batch|alternate|slack`. Omit both for the original single-copy protocol. All copies come from one accepted packet. They share its release time (saved edge plus delay) and deadline (saved edge plus lifetime). Earlier due originals go first, with a tie going to the first copy. The receiver only observes the address and lanes. Each accepted copy occupies one service opportunity without consuming a read credit or refreshing the deadline.

- **Batch** keeps the port until the copies finish.
- **Alternate** grants one due original after each copy when possible.
- **Slack** makes that same grant only when the remaining time covers it. At edge t with R copies left, grant if **t + R × G ≤ deadline**. G is the largest cyclic gap between ready edges in the configured mask. One original and R − 1 copies must transfer before the final copy can appear. The final handshake itself may occur later. A fixed gap bound lets the scheduler decide without looking at future requests.

Once offered, either type of packet holds the port until accepted, including across reset. The scheduler cannot switch winners when slack expires during a hold. Arbitration is on the memory side. Its knowledge of pending copies is specific to this synthetic source.

## Checking the results

The sweep uses one tag, two slots, three sequence bits, lifetime 16, delay 1 and one-clock reads. A reset at edge 0 precedes all traffic. The port is ready at 18 and every P clocks thereafter. For K copies the last batch offer has age 1 + (K − 1)P. Alternation raises this to 1 + 2(K − 1)P. For this workload the spare turns available to the slack policy are floor(15/P) − (K − 1), capped between zero and K − 1. These formulas assume originals are available between copies. The driver checks each window against C++ output and requires an explicit error for late traffic.

The independent [Python verifier](../verify/wire.py) sorts bank grants by due time and reconstructs whole handshakes using the ready mask and reset edges. It checks every copy window, wire payload and maximum wait. Separate checks follow PE inputs, stores and the published matrix. In the JSON, `echo.windows` lists inclusive first-offer and discard edges. `echo.max_wait` counts clocks from a bank reply's due edge until acceptance, including cancelled originals and final drain. It excludes copies and time before issue.

| 240 inputs per policy | Within bound | Rejected |
|---|---:|---:|
| Batch | 45 | 195 |
| Alternate | 16 | 224 |
| Slack | 45 | 195 |

All 106 admitted simulations return **−77568**. In the 45 inputs accepted by both batch and slack, slack lowers peak wait in 16 and ties in 29. Commit times match in all 45. The 614 rejections are outside the traffic contract. The grid deliberately spans slow service and long bursts, so these counts do not estimate failure probabilities.

In the CSV, `offer_age` is the last offer age on success or the predicted age of the first missed copy on rejection. `opportunities` records original transfers (R), copies (C) and idle slots (-). Rejected rows omit performance data.

## A reset defeats the reservation

[Replay the failure with a reset budget](RESERVE.md) to compare the gap rule with an arbiter that reserves extra ready edges.

The [reset test](../tests/test_burst.py) uses P = 4, three copies and lifetime 13. At edge 23 the scheduler can grant one original with exactly enough time left. Without interruption the last copy appears at 31. A reset at 26 removes the promised ready edge. The original holds until 30, the second copy occupies 31–34 and the third misses its deadline. Batch still fits because it offers the second copy at 23 and the third at 31.

The ready mask bounds service gaps only while service is enabled. This experiment gives no general deadline guarantee under reset, simultaneous bursts, corruption or unbounded delays. All clocks are simulated. The study does not measure hardware area, clock rate or power.
