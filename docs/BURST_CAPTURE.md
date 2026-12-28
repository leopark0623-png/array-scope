# Where should a recorder save its row count?

[ArrayScope](../README.md) · [Try the burst experiment](../sample-gap.html#burst) · [Single loss and repeat](SAMPLE_GAP.md)

A two-bit Gray marker locates a single lost row and a single repeated row during a stall. What happens if the recorder drops **three consecutive rows**? The marker now wraps. An advance by four clocks and a second copy of the same clock can both leave the marker unchanged.

## A five-clock counterexample

The [C++ sink probe](../src/coupled.hpp) holds the same valid word with ready low on edges 2–6. Its Gray codes are 11, 10, 00, 01, 11. Lose edges 3–5. We can double either surviving endpoint and see three copies of exactly the same row.

| Source edges recorded in this window | Rows saved before edge 6, including edges 0 and 1 | Rows saved before edge 7 |
| --- | ---: | ---: |
| 2, 2, 6 | 4 | 5 |
| 2, 6, 6 | 3 | 5 |

The final length, every payload and every marker agree. One **separate** count before edge 6 resolves the collision. Waiting until edge 7 loses the evidence.

With intact markers and known frame endpoints, two arbitrary losses and one duplicate still permit unique alignment. The first surviving edge lies in 0–2. Between recorded rows the source index advances by 0, 1, 2 or 3. The Gray phases distinguish all four steps. The reference length accounts for trailing losses. A third loss is the first opportunity for a step of four. Five source clocks are the shortest window with two survivors separated by four.

## Experiment

The [generator](../examples/burst_capture.py) checks the instrumented C++ job against the ordinary build and the [independent reference](PEER_AUDIT.md). It then edits only the recording. There are 126 starts for a burst of three and 125 surviving choices to double. Grouping complete logs gives 14,736 singleton logs and 507 pairs. **1,014 of 15,750 histories are ambiguous.** No probabilities are assumed.

For boundary c, save the number of rows actually written for source indices below c, minus c. The five possible offsets from −3 through +1 fit in three bits. A predetermined schedule and a reliable side channel are assumed. The decoder cannot recover this metadata by counting rows in the damaged file.

| Count schedule on 128 clocks | Internal boundaries | Extra bits per trace | Ambiguous histories |
| --- | ---: | ---: | ---: |
| None | 0 | 0 | 1,014 |
| Every 16 clocks | 7 | 21 | 1,014 |
| Every 8 clocks | 15 | 45 | 242 |
| Every 4 clocks | 31 | 93 | 0 |
| Before a row recurs | 24 | 72 | 0 |

Periodic schedules start at edge 0. The final count is already known from file length. The two Gray bits per row are common to all plans. The 21-bit saving excludes storage for the schedule, control logic, transport and protection of the counts. A periodic counter may be simpler in hardware. These are synthetic data budgets, with no measured hardware area or speed.

### Why 24 boundaries are necessary for this trace

Scan the known reference. Start a new frame before a complete tuple of valid, ready, word and marker repeats within the current frame. The counts split the observed sequence into matching frames. Every tuple then identifies exactly one source position inside its frame, so counting its appearances recovers its multiplicity. This works even when the three losses are separated.

For each chosen boundary c in this example, rows c−4 and c are equal and both belong to the window starting at or after the previous cut. Drop the three rows between them. Doubling either endpoint gives identical samples. Only counts taken before edges c−3 through c can distinguish these histories. The [test](../tests/test_burst_capture.py) constructs 24 such **disjoint** sets of useful boundaries. Every fixed count schedule must hit each set. The scan meets that lower bound.

For these 24 locations, we also enumerated all 52 partitions of the five offsets. Even the best single mapping reused at every location leaves 32 ambiguous histories with four labels, 78 with three and 186 with two. This establishes the three-bit requirement for that fixed-width, shared mapping. Other encodings or other locations could have different costs.

## Replay both explanations

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open [sample-gap.html](../sample-gap.html#burst) locally. The burst panel lets you choose a collision and compare five count schedules. To reproduce from source, use Make, C++17, Python 3.10+ and Node.js 18+ from the project root. Choose a new output directory.

```sh
make burst-capture-check sample-gap-check
python3 -B examples/burst_capture.py --example build/burst
python3 -B -m verify.burst_capture build/burst/reference.csv build/burst/samples.csv
python3 -B -m verify.burst_capture build/burst/reference.csv build/burst/samples.csv --offsets build/burst/repeat2.csv
python3 -B -m verify.burst_capture build/burst/reference.csv build/burst/samples.csv --offsets build/burst/repeat6.csv
```

Run the last three commands individually. Each intentionally exits 1 for a damaged capture. The same file yields two witnesses without counts, then one witness each with repeat 2 or 6. Exit 0 means the only history is clean. Input errors exit 2.

## Decoder contract and limits

The [decoder](../verify/burst_capture.py) takes the [full AS2 reference and sink CSV](SAMPLE_GAP.md#import-a-recording) with any supported marker width. Optional ASCII CSV starts with `before,offset` followed by strictly increasing internal source boundaries and signed offsets, for example `6,-2`. An offset inconsistent with every path yields `unexplained`. The CLI reports an exact history count and up to two witnesses. Drops and repeats refer to original zero-based indices.

After i source rows, d omissions and r doubles, the observed cursor is i−d+r. Try zero, one and two matching copies, rejecting inconsistent counts. Histories at the same state have the same possible suffixes. Add their counts and retain two examples. At most eight states survive per edge for d ≤ 3 and r ≤ 1. Runtime is linear for these budgets. The independent tests compare against exhaustive multiplicities on short binary inputs and direct row replay on every burst. The [demo test](../tests/burst_capture.cjs) checks all 507 collisions under all five schedules.

A unique explanation assumes a correct reference and faithful source tagging. Restarting the marker at zero on the last edge of the first six samples mimics dropping 5 and doubling 4. The test rejects that explanation with a trusted zero offset before 5. There is no general guarantee against marker faults, reordering, incorrect counts, or a recorder failure after counting. No RTL simulation or physical capture is implied.
