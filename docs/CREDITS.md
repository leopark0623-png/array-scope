# Two ways to spend 12 bytes on bank replies

[ArrayScope](../README.md) · [Offline comparison](../credits.html) · [Results](../examples/credits.csv) · [Inputs](../examples/bank-reset.txt)

A reset can cancel a matrix multiply after its banks have sampled operands. Should the memory interface keep space for an old reply so the replacement can issue immediately? Or should it wait for old replies and spend both slots on parallel reads within a job?

On this 3 × 3 array, one packet can carry three signed bytes from each operand. **Drain × 2** reserves both slots for one generation. **Tagged × 1** reserves one per generation. Each budgets 12 bytes for packet data. The two controls below show what happens when the budget changes.

| Policy | Active credits | Payload capacity | Mean clocks | Range |
| --- | ---: | ---: | ---: | ---: |
| Drain | 1 | 6 B | 513.19 | 489–633 |
| Tagged | 1 | 12 B | 506.44 | 198–795 |
| Drain | 2 | 12 B | 360.75 | 309–438 |
| Tagged | 2 | 24 B | 303.84 | 165–456 |

The [study](../examples/credit_study.py) varies only reset time and design on a synthetic pair of 4 × 3 by 3 × 5 products. Each product spans four tiles. Counts start at clock 0 and include the edge that publishes the replacement's 80 bytes. The means weight every reset from 15 through 78 equally. The first two reads under two credits issue at 13 and 14. Both are due at 77, but the first ready edge is 78. This deliberately selects a window in which reset can cancel both. The single-credit baseline has only the first request pending. The distribution does not estimate field performance.

## See the winner switch

Open the extracted ZIP's [credits.html](../credits.html). Drag the upper slider across 64 paired points. Below it, replay the two marked examples with **First retry read** and **Old reply**. Select a different design to keep the clock fixed up to the end of its trace.

* **Reset 15.** Tagged × 1 issues at 28. Its next two requests at 29 and 93 both hit phase 13 of the 16-clock latency pattern, each costing 64 clocks before eligibility. Drain × 2 drops the old replies at 78 and 79, reuses a credit at 79 and finishes in 360 clocks against 633.
* **Reset 20.** Tagged × 1 starts at 34. Its first tile issues at 34, 35, 38, 39, 40 and 43, avoiding both long phases. It takes 198 clocks against 360. The two-credit drain design starts at 79 again.

Drain × 2 wins 49 of 64 equal-budget pairs. Holding two active credits fixed and doubling payload capacity for tagged restart produces 33 wins, 23 ties and 8 losses for tagged. These are distinct comparisons. Equal payload capacity leaves tag storage, arbitration, muxes and timing unconstrained.

## Reproduce

From the project directory, use a C++17 compiler, Python 3 and Node.js.

```sh
make
python3 -B examples/credit_study.py --check
python3 -B -m unittest discover -s tests -p test_credits.py -v
node tests/credits.cjs
build/arrayscope --resume 1 --order snake --size 3 --banks 4 --bandwidth 3 \
  --copy-width 1 --stage 3 --recycle 1 --split-words 1 --read-ready 101 \
  --write-ready 01 --response-ready 10011 --trace 1 --inspect 1 --tap 1 \
  --replace 1 --commit-ready 001 --audit-output 1 --response elastic \
  --credits 2 --return-path drain --reset-at 15 \
  --latency 1,1,1,1,1,1,1,1,1,1,1,1,1,64,63,1 \
  < examples/bank-reset.txt > build/credits.json
```

Change both the policy and credit count to compare the two 12-byte designs. Use `--latency 1,36,2 --reset-at 19 --return-path tagged` in place of the corresponding options with two credits for a different failure mode. Reply 14 arrives at 18 ahead of 13. Reset flushes 14 from the buffer. Only 13 still needs a discard, at 49. Waiting for a second obsolete reply here would strand the replacement.

## Clock contract

The [stream](../src/stream.hpp) defaults to [one credit](RETURN_PATH.md). Explicit `--credits 1|2` requires elastic bank responses, a return policy and a latency pattern. The [single-tile probe](REORDER.md) has a separate interface.

1. Reset takes priority over transfers. It cancels all current credits, discards partial diagonals and invalidates buffered replies. Memory retains byte snapshots of unreturned requests. Drain blocks issue through the last discard, allowing a new read on that same edge. Tagged can overlap up to two obsolete and two current packets.
2. The single port offers the earliest eligible packet, breaking ties by issue time. Eligibility is issue clock plus the delay indexed by absolute issue clock modulo the pattern length. Low ready holds the offer, including on stale replies. An accepted current reply fills its reserved slot.
3. Collect at most one filled packet in issue order, including a head arriving this clock. A packet contains the bank grants of one issue edge. Conflicting lanes need further rounds. Advance the mesh on the last round of a diagonal or on an empty pipeline tail. Panel release follows actual last use at the mesh.
4. Issue at most one new packet into a free credit, including one just collected. Reserve each lane once. The issue cursor can lead the mesh but cannot cross a forced hold or a tile boundary. The trace's `step` is the mesh cursor. A row's grants may refer to a later diagonal.

At depth two, `collect` is the issue clock of the packet consumed by the lane collector. It may differ from the simultaneous `response.issued`. The oldest cancelled issue remains in `cancelled.issued`. The `return_path` object lists memory-owned IDs in `aborted`, buffered IDs in `flushed`, accepted stale pairs in `drops` (issue, discard) and any stale IDs still outstanding at commit. It counts younger replies accepted ahead of a missing head in `overtakes`. Peak counts occupied slots including old and buffered packets. Multiply the slot count by `responses.bytes` for payload capacity.

## Checks and limits

The [Python calendar](../verify/dual.py) transposes per-bank queues into rounds and uses a heap for service. A second pass reconstructs ownership from issue timestamps and byte values. The [physical replay](../verify/recycle.py) checks single-port use, storage reuse and injected lanes. [Regression tests](../tests/test_credits.py) compare every trace row, PE prefix sums and stores, including a commit with two stale replies, a 16-wide mesh, forced holds and deliberately corrupted traces. The [viewer test](../tests/credits.cjs) checks eight captures against fresh C++ runs.

This is a cycle model with one reset and same-shape replacement. The trace stops at publication even if obsolete packets remain. [Repeated replacement](SERIES.md) adds a finite tag budget, a reuse guard and post-commit drain accounting. The comparison excludes synthesis, physical area, frequency and measured hardware performance.
