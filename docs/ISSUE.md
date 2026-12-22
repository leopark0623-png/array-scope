# Where did the wait go?

[Open the offline comparison](../issue.html) · [Three-bit cases](../examples/issue.csv) · [Width sweep](../examples/issue-width.csv) · [ArrayScope](../README.md)

A response can spend less time in a queue because the request entered it later. Does changing the arbiter actually deliver the same data earlier? To find out, match each term of a signed dot product across [Reserve and Paced](PACE.md). Follow each issued read until the receiver accepts or discards it, even after the last duplicate has left the port.

## Follow three reads

Extract the project ZIP and open **issue.html**. Each selection starts on the term discussed below. Term numbers in the viewer start at one. Generation 1 starts with a reset at edge 0.

| Extra reset | Sequence bits | Read | Reserve → Paced response wait | End edge | Full run in clocks |
|---|---:|---|---:|---:|---:|
| 26 | 3 | G1 term 4 | 10 → 6 | 31 → 31 | 78 → 78 |
| None | 2 | G1 term 10 | 1 → 0 | 36 → 38 | 79 → 79 |
| 22 | 1 | G2 term 32 | 0 → 0 | 143 → 141 | 146 → 144 |

**The wait moves.** With a reset at 26, both reads have an ideal source edge of 20. Reserve issues at 20. Paced has two occupied credits and waits until 24. The response becomes due one edge after issue. Both reads are discarded at 31, eleven clocks after the source edge. Select the next term to see the four clocks of delay pass to a read that can issue immediately once it reaches the head.

**The read finishes later.** Without another reset, term 10 reaches the head at 34 under both policies. With two sequence bits, Paced has to wait three clocks for a reusable address. It issues at 37 and returns immediately upon becoming due at 38. Reserve issues at 34 and waits one clock after the due edge. Paced saves one response clock but loses three before issue.

**An avoided request changes a later job.** With one sequence bit and a reset at 22, Reserve issues G1 term 4 at 21 and discards it at 31. Its key (tag 0, slot 1, sequence 1) remains unavailable until 44 under the [13-clock guard](GUARD.md). Paced never issues that read. Select G2 term 4. Reserve must wait for that key, while Paced can use sequence 0 at 42. The two-clock advantage recurs every fourth term through term 32. Both jobs publish −77441. The final term has zero response wait in both runs.

## What each bar measures

This synthetic fixture uses a 1×1 array, 32 terms, one bank round per term, two credits, one tag, no planned holds and an always-ready response port. Every original has a one-clock flight. There are 16 load edges after each reset. For zero-based term q and reset edge z, the ideal source edge is R = z + 17 + q. This is a fixed one-read-per-clock reference, independent of arbitration. It does not model a physical request queue.

| Interval | Calculation | Meaning |
|---|---|---|
| Inherited | H − R | H is the first visit to this term. Earlier terms delayed it. |
| At head | I − H | I is the issue edge. The audit records each blocked visit. |
| In flight | D − I | The first possible return edge D is I + 1. |
| Response wait | T − D | T is the edge of acceptance or discard. |

The sum is T − R. Several reads can inherit the same blocked clock. Adding all their latencies would double count elapsed time. The model reports whole-job cycles separately.

The [decoder](../examples/issue_study.py) joins each issued address to the next original transfer for that address. It ignores copies and releases the association at transfer. Policy comparisons use **generation and term**, since addresses can change between runs. A superseded job can have accepted reads before its reset. A discarded read has a real end edge. A read prevented by reset has no latency sample. Try resets 21 and 24 to see this distinction. Every final job must issue all 32 terms.

## Width sweep

For each sequence width, vary the duplicate count from 3 through 10. Choose zero, one or two extra resets from edges 19 through 31. Both arbiters receive a budget of two resets. Each of the 736 settings runs twice per width, with the same operands and ready pattern.

| Bits per slot | Matched reads | Reserve only | Shorter response wait under Paced | Of those, earlier / tied / later end | Faster jobs under Paced |
|---:|---:|---:|---:|---:|---:|
| 0 | 25,008 | 0 | 0 | 0 / 0 / 0 | 0 |
| 1 | 25,984 | 34 | 22 | 0 / 22 / 0 | 5 |
| 2 | 26,868 | 194 | 177 | 0 / 173 / 4 | 0 |
| 3 | 26,978 | 240 | 250 | 0 / 250 / 0 | 0 |

Of **104,838 matched reads**, 449 had a shorter response wait. None of these ended earlier. Five of 2,944 paired runs finished one or two clocks sooner and the rest tied. All five used nine copies and one bit. Their extra resets were 22, 23, (22, 23), (22, 24) and (23, 24). The 40 earlier returns were all in the final jobs of those five runs.

With three bits, 128 cases have a smaller maximum T − R over each policy's own issued set. **All 128 omit at least one read** under Paced. Among matched reads, 546 end later and the rest tie. Only 14 of the later reads belong to final jobs. This explains why [peak response wait](PACE.md) alone is a poor predictor of program runtime.

The three-bit CSV uses zero for an absent extra reset. The early and late columns compare T under Paced with T under Reserve. Columns starting with shorter restrict that comparison to reads with lower T − D. Final counts only the last generation. Peaks use T − R across all issued originals. Runtime deltas in the width summary are Paced minus Reserve.

## Reproduce and check

Run from the ArrayScope directory with C++17, Python 3 and Node.js.

```sh
make all
python3 -B examples/issue_study.py --capture 9 22 reserve2 1 > reserve.json
python3 -B examples/issue_study.py --capture 9 22 paced 1 > paced.json
python3 -B examples/issue_study.py --check
python3 -B -m unittest discover -s tests -p test_issue.py -v
node tests/issue.cjs
```

Use `none` or a comma-separated list for extra resets. The checker reruns 5,888 sweep simulations plus the viewer presets. It checks the [issue decisions](MODEL.md), wire ownership, operand timing, stores and final signed value. The three-bit sweep also checks the independent [burst replay](PACE.md). The [tests](../tests/test_issue.py) alter decision fields and remove a return to exercise failure paths.

The width changes how often finite addresses can be used. Each extra sequence bit also doubles the possible identities per slot. The study measures model clocks only. It provides no synthesis area, clock frequency, hardware timing or general speedup guarantee. The source reference assumes a single round per term and would need a different definition for fragmented bank reads.
