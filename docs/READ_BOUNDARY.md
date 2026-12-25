# When one extra clock changes the winner

[ArrayScope](../README.md) · [Offline predictor](../duplex.html#boundary) · [All 32 reset and mask combinations](../examples/read-boundary.csv)

At a second reset of 31, increasing a cancelled read's delay from 45 to 46 moves publication from clock 76 to 80. The competing design publishes at 78. Yet increasing the same delay from 20 to 21 **saves** four clocks.

![Publication versus reload delay with a second reset at 31](../examples/read-boundary.svg)

## Reproduce

Use Make, C++17, Python 3 and Node.js. From the project root run

```sh
make boundary-check
make boundary-sweep
python3 examples/pair_replay.py --read --second 31 --mask 0001 --delay 46 --keep
python3 examples/pair_replay.py --read --second 31 --mask 0001 --delay 46 --slots 3
```

Open duplex.html locally and choose **Read boundary**. Use **Competing replies** and move the slider one step to the right. The browser computes both schedules from the inputs. The CSV summarizes the checks and is never loaded by the predictor.

## Why the reset edge matters

Use the same [three jobs](PAIR_REPLAY.md) and alternating spill banks. Both layouts have 28 bytes of scratch. Only the middle job's pass 1 read of the last word has variable delay D. All other accepted requests become eligible after one clock. The first reset is at 12. The second, X, cancels the current job and blocks both issue and retirement on that edge.

Keeping two sums local lets the controller request the last word at 30. The three-slot layout first reloads the leading pair at 30, merges and stores it, then requests the last word at 34. A reset on either candidate edge suppresses that request. Only X from 31 through 34 exposes the retained layout alone to the delayed reload. Across the other 12 reset positions tested, retention wins at every delay from 1 through 64.

| X | Always ready, tie | Always ready, first third-slot win | One in four, first third-slot win |
|---:|---:|---:|---:|
| 31 | 39 | 40 | 46 |
| 32 | 40 | 41 | 46 |
| 33 | 41 | 42 | 50 |
| 34 | 42 | 43 | 50 |

The table entries are **delays**, measured from issue. With the intermittent mask there is no tie in this range.

## Derive the threshold

The [event predictor](../examples/read_boundary.js) jumps between dependent operations. For the final job, the first three-slot stores issue at X + 10 and X + 12. With the pair local, the tail store issues at X + 11. Both first reloads can start at X + 18 subject to the preceding write retiring on an earlier edge. Each reload's response schedules the merge one clock later and the store or output two clocks later. Publication needs one more edge after the last output and every outstanding response.

For X in 31 through 34, all slow traffic is absent from the three-slot design. Its four successive reload replies with continuous service occur at X + 19, X + 23, X + 32 and X + 36, giving publication B = X + 39. With mask 0001, each response must use a clock congruent to 3 modulo 4. The first reply is at 4 ceil(X/4) + 19, then the other three land 8, 20 and 24 clocks after it. Hence B = 4 ceil(X/4) + 46.

The retained layout finishes useful output before B throughout this window, including service collisions. Find the last open response edge L strictly before B. At the crossover the old read is the only outstanding request. It can retire by L exactly when 30 + D ≤ L. The first losing delay is therefore **L − 30 + 1**. At X = 31 and mask 0001, B = 78 and L = 75. Delay 45 retires at 75. Delay 46 becomes eligible at 76, catches the next opening at 79 and publishes at 80.

## Why a slower response can help

With X = 31 and mask 0001, a useful read issued at 49 is due at 50. Arbitration uses earliest due time, then issue order. The mask restricts when the winner can retire.

| D | Old read due | Old reply | Useful reply | Retained publication |
|---:|---:|---:|---:|---:|
| 20 | 50 | 51 | 55 | 70 |
| 21 | 51 | 55 | 51 | 66 |

At D = 20, the older request wins the tie. At 21, useful work gets the lane first. A model that simply adds a final drain delay misses this dip.

## Verification and limits

The [runner](../examples/read_boundary.py) compares each C++ trace with the Python reference and spill monitor. A [separate check](../tests/read_boundary.cjs) compares the JavaScript prediction against both layouts at 16 reset positions, 64 delays and two masks. It checks the target read, every final request and reply, address stalls, last output and publication. It also checks the threshold formula and rejects five altered observations. The [view test](../tests/boundary_view.cjs) exercises the controls in Node.

This model assumes the fixed clipped shape, ordered passes, alternating banks, one dedicated response lane and no queue-full stalls. Earlier short requests clear before final traffic. The pass 1 store at 33 is included when it can compete with the delayed read. The predictor omits unrelated early requests. The sweep fails if a full-queue stall appears. Results are synthetic cycle counts. They establish neither physical timing nor behavior under a shared lane.

To regenerate the reviewed artifacts run `python3 examples/read_boundary.py --write` and `node tests/boundary_view.cjs --write`.
