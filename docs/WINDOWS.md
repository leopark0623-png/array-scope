# Recovering a missing observation with a second sample

[Move the sampling window](../windows.html) · [Original fault experiment](DISTURBANCE.md) · [Controller](../src/stream.hpp) · [Exhaustive replay](../examples/replay_repeat.py)

One missed input grant can change **both** the time spent waiting and the controller's estimate of port alignment. In the [three-job workload](../examples/blind.txt), 13 missed deadlines disappear when a diagnostic replay supplies the clean retry decision. A live controller cannot ask for that decision. Can it infer it from handshakes already seen by the reset edge?

## Compare two starts

Open the viewer from the extracted project. **Collision A** and **Collision B** both produce 001001 on clocks 0–5 and reset at 280. A six-bit prefix cannot distinguish them. Read three bits starting at clock 6 instead and combine them with the original three.

| Case | Offsets | Denied clock | 0–2 | 6–8 | OR | Row | Retry | Clocks |
| --- | --- | ---: | --- | --- | --- | ---: | --- | ---: |
| A | (3, 0, 4) | 0 | 001 | 101 | 101 | 10 | Immediate | 476 |
| B | (0, 0, 4) | 3 | 001 | 001 | 001 | 2 | Wait one | 471 |

The first read in A was eligible at launch. Its second sample recovers the missing one. In B the zero was genuine. Retrying A with the original 001 decision takes 481 clocks. Retrying B immediately also takes 481. The same reset parity and table now serve both starts.

## Why it works and when it fails

A sample is one only when an A or B beat is accepted. For a read offer on every sampled clock, the clean samples at *j* and *j + P* are equal if the ready pattern repeats every P clocks. With at most one suppressed handshake, a clean one survives in at least one of the two positions. A clean zero remains zero in both. Bitwise OR therefore recovers the clean word. This reasoning requires equal underlying opportunities, including demand, at both positions.

The controller uses the **actual** reset edge modulo the configured modulus. Restoring the word does not prove that reset parity survives. For these jobs the six-period read mask, alternating write mask and fixed accepted-byte trigger preserve the clean decision in every replay. The address is twice the merged word plus reset parity. A separate Python calendar reconstructs each word and checks the decision, trace, stored bytes and published matrices.

- **Wrong period.** At (0, 0, 4) with no loss, sampling at 5 combines 001 with 100. This selects 101 and changes a 471-clock pass to a 481-clock miss.
- **Short demand.** Three 1 × 1 jobs on an always-ready port produce 110 then 000 with the second window starting at 3. Denying clock 0 produces 011 then 000. The port has moved on to writes. The [regression](../tests/test_windows.py) checks this counterexample and five other periodic masks with sustained demand.
- **Added latency.** With one extra clock after reset and the same table, A takes 481. The decision logic has a timing budget. The experiment charges a whole extra cycle without retuning the table.
- **Multiple losses.** Losing both copies of a one defeats OR. The injector models one loss per run. No guarantee is made for bursts.

## Same 3,190 targets, different observations

The 2 × 2 INT8 mesh, 187 B reserved payload, 60 clean starts and 479-clock deadline are unchanged. Each trial suppresses exactly one accepted read from a clean run. All policies in this comparison preserve the clean actions. Each count weights every eligible transfer equally.

| Policy | Dense wait bits | Late | Recovered vs original | Newly late |
| --- | ---: | ---: | ---: | ---: |
| Original three bits + parity | 16 | 385 | 0 | 0 |
| Five consecutive bits + parity, protect passes | 64 | 379 | 6 | 0 |
| Five consecutive bits + parity, minimize count | 64 | 377 | 9 | 1 |
| Two three-bit windows, OR + parity | 16 | **372** | **13** | **0** |

The two-window policy matches the pinned diagnostic on all 3,190 trials. Peak completion is still 484 clocks. Of the 372 misses, 360 are from losses at clock 9 or later. Early observation alone cannot undo lost service. This is a comparison on a finite synthetic workload, with no global optimality claim.

The C++ implementation retains two three-bit words for inspection. Compared with the original it uses three additional history bits, three bitwise OR operations and a second capture enable derived from the clock index. Wait bits describe only the binary lookup contents. They exclude counters, gating, decoding, wiring and layout fields. No RTL synthesis, clock rate or device measurements are implied.

## How much could a better wait recover?

Partition the 360 misses from denials at clock 9 or later by the job that lost the grant. The initial job accounts for 105 and the cancelled update for 50. The remaining 205 occur during the retry itself, after the decision. Keep those separate because changing the launch time could change which transfer is denied.

For the **155** pre-reset misses, grant an informed scheduler the best nonnegative retry wait per case, keeping layouts and reset unchanged. The masks repeat together every 30 clocks. Adding 30 to the wait preserves the entire cold retry schedule and increases completion time by 30. Testing 0–29 therefore covers every possible optimum. The [wait bound](../examples/retry_bound.py) checks all 30 waits in C++ for each of 24 distinct offset and reset pairs against an independent suffix calendar. It then replays the winning wait separately for every missed case.

Only **6 of 155** can meet the deadline even with this information. For example, at (0, 0, 0) denying clock 266 leads to reset at 278 and a finish at 480. Immediate retry gives 475. This experiment measures available slack. It does not supply a deployable way to choose the winning delay. The other 149 require a change beyond the wait alone.

## Viewer scope

The viewer isolates 270 denials at clocks 0–8 and 60 clean starts. Each row stores 12 actual handshakes, reset time and three C++ completions with delays of 0, 1 and 2. Their prefixes through reset must agree. Moving the window selects one of these completions. The original comparison always uses the first three bits alone and zero decision cost.

| Second start | Extra clock | Late clean / 60 | Late early / 270 |
| ---: | ---: | ---: | ---: |
| 5 | 0 | 7 | 45 |
| 6 | 0 | 0 | 12 |
| 7 | 0 | 4 | 38 |
| 6 | 1 | 10 | 53 |

The [viewer replay](../examples/replay_windows.py) drives all 330 rows at seven offsets and both costs through the closed-loop executable. The separate full sweep uses offset 6 and no added latency.

## Reproduce

Run these commands from the project root. The three optional exhaustive scripts use the checked-in fixtures.

```sh
make all
python3 -B -m unittest discover -s tests -p test_windows.py -v
node tests/windows.cjs
python3 -B examples/replay_repeat.py
python3 -B examples/replay_windows.py
python3 -B examples/retry_bound.py
make check
```

For collision A use the [single-denial command](DISTURBANCE.md#reproduce-the-first-failure) with `--commit-ready 10000` replacing `--commit-ready 00100` and add `--repeat-after 6`. Keep `--deny-read-at 0`. Expect `first=1`, `second=5`, `history=5`, `index=10` and 476 clocks.
