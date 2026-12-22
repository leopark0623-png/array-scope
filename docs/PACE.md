# Which read waits the longest?

[Open the latency demo](../pace.html) · [Trace CSV](../examples/pace.csv) · [Reset deadlines](RESERVE.md) · [ArrayScope](../README.md)

A memory read that returns early frees a slot. The next read may then sit behind a burst of copies, even if a reset cancels its work. How much can the arbiter reduce that wait while preserving the deadline and the number of original transfers before the last copy?

## Follow one cancelled read

Extract the ZIP and open **pace.html**. Choose **Cancelled reads**. One reply transfers at edge 18, nine copies of it become eligible at 19 and resets interrupt service at 21 and 24. All copies must appear by 31. The port can transfer one packet on every non-reset edge.

| Policy | Edge 20 | Edges 22 and 23 | Longest wait | Total |
|---|---|---|---:|---:|
| Reserve | Accept a read and issue another | Drop a cancelled read, then discard a copy | 21 → 32, 11 clocks | 76 |
| Paced | Discard a copy | Drop both cancelled reads | 19 → 22, 3 clocks | 76 |

Reserve issues a read on edge 20 that becomes due on the first reset. It still occupies a slot until edge 32, **one clock after the final copy**. Stopping the timer at that copy would miss the worst wait. Paced keeps the two slots occupied at 20, so it avoids issuing this extra read. Both schedules complete two original transfers before the last copy. That count includes cancelled transfers. Both replacement jobs first issue at 41 and publish **−77314** at 75.

To hold the total number of issued reads fixed, select nine copies and just one reset at **26**. Both policies now discard the slowest read at 31. It is due at 21 for Reserve and at 25 for Paced. Peak wait falls from **10 to 6 clocks**, and both runs take 78 clocks. The later due time matters because this metric excludes time before issue.

[Match the same logical read](ISSUE.md) to include time before issue. The four clocks saved here are spent waiting for a free credit. In the two-bit example a response can even wait less and finish later.

## How pacing works

The [C++ policy](../src/stream.hpp) retains the [existing deadline check](../src/wire.hpp), including the rule that a held packet keeps its grant. With a full-rate mask, the number of spare transfers is the inclusive time left through the deadline minus remaining copies and the reset budget. When exactly two spare transfers remain and at least two originals are due, first send enough copies to reach half the burst, rounded up. Each copy consumes one edge and reduces the outstanding copy count by one, keeping the spare count constant. The next two original turns can then split a long run of copies.

This rule only defers optional original grants. It falls back to Reserve after an observed reset in the burst or when the repeating mask has a zero. It never reads future reset positions. The [wire checker](../verify/wire.py) independently explores reset placements to ask whether two extra grants fit but three would fail.

## Results and limits

The synthetic workload is a 32-term signed dot product with two credits, one tag, three sequence bits, unit response latency and a 13-clock copy lifetime. Reset at zero starts the job. Test 3–10 copies and every choice of zero, one or two further reset edges from 19 through 31. This yields 736 inputs and 1,472 C++ runs. Both policies meet every deadline, serve the same number of originals before the last offer on each input and finish at the same time.

| Change under Paced | Inputs |
|---|---:|
| Lower peak, same number of reads issued | 105 |
| Lower peak, one fewer read issued | 96 |
| Lower peak, two fewer reads issued | 72 |
| Same peak and issue count | 463 |
| Higher peak | 0 |

**273 peaks fall, but runtime stays flat.** Of those improvements, 266 involve a cancelled read as the first peak under Paced. In the 168 cases with fewer issues, the avoided requests belong to work superseded by reset. The final job still consumes 32 reads. This experiment measures response waiting and speculative traffic. It establishes no general throughput, energy or hardware timing benefit.

The [offline search and queue model](../examples/pace_study.py) evaluate 22,184 legal schedules with the same original service count as Reserve. The first copy wins the initial tie. The search allows no voluntary idle edge and may see future resets. The queue model reconstructs slot reuse, one issue per edge, cancellation, 16 reload clocks and the remaining transfers through drain. It compares every original due edge, completion and disposition with the simulator. Separate checks follow operand delivery, stores and the published matrix.

Paced matches the offline minimum on **557 of 736** inputs. In **Offline advantage**, four copies and resets at 27 and 30 give peaks of 6 for Reserve, 5 for Paced and 2 for offline search. The search may change how many reads are issued before reset. Its minimum is a reference for this specific objective. The 179 gaps do not establish how many a scheduler without advance notice could close.

## Reproduce

From the extracted project root with a C++17 compiler, Make, Python 3 and Node.js, run

```sh
make build/arrayscope
python3 -B examples/pace_study.py --capture 9 21,24 reserve2 > build/early.json
python3 -B examples/pace_study.py --capture 9 21,24 paced > build/paced.json
python3 -B examples/pace_study.py --check
python3 -B -m unittest discover -s tests -p test_pace.py -v
node tests/pace.cjs
```

Use `none` for no extra resets. The driver labels the baseline `reserve2` for its two-reset budget. For the raw simulator, use `--echo-policy reserve --reset-budget 2` or `--echo-policy paced --reset-budget 2` with the other [burst options](MODEL.md). The default remains batch.

In the CSV, reset zero denotes an unused selection. Paths start at 19. C marks a copy, R an original, X a reset and F the final copy. Each peak spans the half-open interval from due to completion, with the earliest winner recorded on ties. The completion is a take or a drop. The [regression](../tests/test_pace.py) covers no-lookahead, altered traces, late offers, sparse masks, invalid options and post-commit service. The [viewer test](../tests/pace.cjs) checks all inputs against the CSV.
