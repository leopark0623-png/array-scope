# Two writes of different widths can collide

[ArrayScope](../README.md) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) · [Replay](../reshape.html) · [Test source](../examples/reshape.py)

Extract the ZIP and open **reshape.html** locally. Select **Conflict** to see the first bad decision, **Late write** to inspect memory and **Result** to compare outputs. Switch from shrinking to growing the matrix. Watch word 1 survive even when word 0 changes. The viewer uses four recorded C++ traces and works offline.

## The smallest example in this study

The first job multiplies [2, 3] by rows [5, 6] and [7, 8]. At depth one it stores two partial sums [10, 12] in a single 8-byte transfer. Reset at clock 6 selects [4, −1] times the column [3, 2]. The new job needs just the first 4 bytes. Its expected answer is **4 × 3 − 1 × 2 = 10**.

| Clock | Address check | Temporary faulty build |
| --- | --- | --- |
| 5 | Issue the old pair | Same |
| 6 | Cancel the computation | Same |
| 11 | Hold the new store | Issue a 4-byte store to word 0 |
| 12 | Still waiting | Memory receives 12 |
| 23 | Old pair reaches memory | Old pair overwrites 12 with 10 |
| 24 | Issue the new store | Request a read of 10 |
| 25 | Memory receives 12 | Wait for the response |
| 45 | Wait for the response | Publish 10 − 2 = **8** |
| 49 | Publish 12 − 2 = **10** | Already finished |

The mutation compares both base and width for a store conflict. It lets the second write pass because its width differs. A full drain hides the fault. In the reverse example the older one-word store clobbers only the low word, producing [8, 28] in place of [10, 28]. The [ownership checker](../verify/recovery_history.py) rejects the two faulty traces at clocks 11 and 12, before either incorrect value reaches memory.

Every transfer starts at an even INT32 word index and covers one or two words. Therefore two transfers intersect exactly when their starting indices match. This simplification depends on alignment. An unaligned port would require comparing ranges or lane masks. Even a cancelled store keeps its original lane count and can update backing memory. A new store waits through the retirement edge.

## Run from the project root

Use Make, a C++17 compiler, Python 3 and Node.js.

```sh
make reshape-check
printf '1 2 2 1 20 1 1 1 6 1 2 3 5 6 7 8 1 2 1 1 4 -1 3 2\n' |
  build/split-k --posted address 2 18,1 1 --reshape overlap 1
python3 -B examples/reshape_stress.py
```

The CLI example returns `c=[10]`, `commit=[1,49]`, `scratch=18`, `peak_scratch=19` and `staging=8`. The test compiles the faulty variant in a temporary directory, compares the embedded traces with fresh runs and checks the controls and memory values at 100 positions in Node. To update the captures after reviewing a trace change, run `python3 -B examples/reshape.py --refresh`.

Use `--reshape drain|overlap READY` in place of [fixed-shape replacement](JOB_SWITCH.md). Keep the [initial header and matrices](SPLIT_K.md) and supply **M K N D A B** for each subsequent job. A and B are row-major signed bytes. The controller validates every record before issuing work, even if the previous job can finish before that reset. M and N range from 1 to 16, K from 1 to 4096 and D from 1 to min(K,128).

The budget, queue sizes, policies, masks and absolute clock persist. Each job reserves its own panels and as many whole partial-sum pairs as fit, allowing a single last word. A new panel layout becomes active only after outstanding panel reads drain. Posted slots keep their payloads across cancellation. Scratch and kept counts describe the published job. The peak reservation and external output staging capacity cover all declared jobs, including unreachable ones. External staging requires four bytes per output word of the largest tile. The default assumes preloaded descriptors and zero extra configuration latency. Append `--descriptor` for [two read beats and atomic activation](DESCRIPTOR.md).

## How long can recovery take?

For a bound using only the observed prefix and configuration, see [recovery deadlines](DEADLINE.md).

The [clock budget](../verify/restart_bound.py) counts clocks after the final sampled reset through publication. For a periodic mask, let G be one plus its longest circular run of zeros. An always-ready port has G = 1. Assume positive bounded delays, work-conserving response arbitration, finite jobs and no further reset.

1. Charge each 8-byte input beat up to G read clocks, each mesh step up to G enable clocks and each merge one clock. Passes use K + passes × (M + N − 2) mesh steps in total. Charge one extra install clock per queued beat.
2. Charge every output pair a write in every pass and a reload after the first pass at the respective maximum grant gaps. This ignores savings from local sums and forwarding.
3. For each possible response, charge its bank's maximum delay plus its response grant gap. Include both full banks at reset. A busy shared lane can postpone a due response, but each competing grant consumes a different budgeted response. During panel refill, the mesh can finish independently, making buffered bytes installable. During a spill hazard the controller stops issuing requests to that port. Neither phase needs an unbounded sequence of new grants.
4. Add one publication grant gap. Summing these costs gives a conservative envelope with no concurrency credit.

For the shrinking example the budget is 88 clocks. Four input beats, two mesh steps, two merges, two writes, one reload and publication cost 12. Two possible old responses and two new ones cost at most 4 × (18 + 1) = 76. The observed span is 49 − 6 = **43 clocks**.

The [seed 109 experiment](../examples/reshape_stress.py) runs 256 schedules across four posted policies and two restart policies. Across 2,048 runs, 1,189,831 modeled clocks and 7,760 sampled resets, all traces matched the independent calendar and direct dots. The longest observed recovery took 3,249 clocks against a budget of 6,408 for that case. This is a sampled regression and an analytical budget under the stated assumptions. There is no formal RTL proof or hardware measurement.
