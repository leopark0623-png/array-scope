# Which slot should issue next?

[Offline comparison](../rotation.html) · [2,640 policy pairs](../examples/rotation.csv) · [Timing oracle](../verify/slot_bound.py) · [Project guide](../README.md)

A two-credit receiver has two physical read slots. With a finite sequence number, the next address in one slot may still be protected against a late duplicate. When both slots are eligible, does the choice matter?

**Sometimes.** Rotating priority saves up to four clocks on this synthetic sweep. It also costs up to seven. The fastest choice depends on which requests are still outstanding at reset. Fixed priority remains the default.

## Try the two counterexamples

Extract the ZIP and open **rotation.html**. Each bar measures clocks from initial reset through commit. A vertical mark shows the earliest completion allowed by the prior transfers for that policy. Select a row with the **Inspect bits** menu. The mask repeats from absolute edge zero.

| Preset | Mask | Flight | Extra reset | Guard | Sequence bits | Fixed | Rotate |
|---|---|---:|---:|---:|---:|---:|---:|
| Four clocks saved | 11000 | 2 | 26 | 29 | 2 | 168 | 164 |
| Seven clocks lost | 11100000 | 1 | 25 | 26 | 1 | 284 | 291 |

**Four clocks saved.** Both runs issue five reads before reset. The last two drain at 30 and 31. Slot 0 has used three of its four sequence values and slot 1 has used two. Fixed starts the replacement job with slot 0. Rotation starts with slot 1. Follow these terms in the final job, numbered from one.

| Term | Fixed issue → return | Rotate issue → return | Why it matters |
|---:|---|---|---|
| 3 | 46 → 50 | 45 → 50 | The earlier issue still waits for the same ready edge. |
| 11 | 80 → 85 | 79 → 81 | A reply due at 82 misses the open edge at 81. The port reopens at 85. |
| 32 | 160 → 165 | 159 → 161 | The phase difference survives to the last term. |

Both histories permit a 164-clock run. Rotation reaches it. A third sequence bit doubles the logical deadline entries from 8 to 16 and both policies then reach 124 clocks.

**Seven clocks lost.** Rotation issues a fourth read at 24, just before reset at 25. Fixed has issued three. The extra response drains at 32 and its address stays protected until 58. All four addresses have now been used. The earliest one is available at 44, two clocks after reload ends. Fixed can still use an untouched address at 42. Both runs meet their respective bounds, yet they finish seven clocks apart. Holding the history fixed is essential when interpreting a bound.

## How the receiver works

The [C++ receiver](../src/wire.hpp) normally tries slot 0 first. With `--rotate-slots 1`, each tag starts with priority for slot 0. Every successful reservation gives the other slot priority for the next request. If the preferred slot is busy or protected, the receiver tries the other one on the same edge. Failed attempts leave priority unchanged. Reset preserves priority, sequence counters and deadlines. The [Python checker](../verify/wire.py) orders slots by their previous grant times.

The logical cost is one preference bit per tag in addition to the [duplicate guard](GUARD.md). With b sequence bits per slot there are P = 2 × 2ᵇ addresses per tag, one deadline per address. The C++ model uses fixed maximum arrays. Entry counts describe the protocol state. No circuit area, frequency or power has been measured.

## Computing an independent lower bound

The fixture runs a signed 32-term dot product on one processing element with a single tag, two credits and one bank round per term. Memory has constant flight L, so original responses stay in issue order. Each ready edge accepts at most one. A transfer frees its slot before that edge's issue decision. No duplicates are injected in this experiment. The guard models the maximum age B of a possible duplicate.

Let I[j] and T[j] be issue and transfer edges, starting at j = 0 for the final job. For negative indices, T refers to prior transfers in order with T[−1] last, including discarded responses. Ignore missing terms. Let S be the later of the first possible issue after the 16 load clocks and the final old transfer. With last reset at z, the first of these is z + 17.

1. Start with I[j] at least S and at least I[j−1] + 1 when j > 0.
2. For j ≥ 2 require I[j] ≥ T[j−2]. Only two reads can be outstanding.
3. When at least P reads precede this one, require I[j] ≥ T[j−P] + B. In any P + 1 consecutive issues some key must repeat. The earlier occurrence transfers no sooner than T[j−P]. Reuse is legal on the expiry edge because service comes first.
4. T[j] is bounded below by the first ready edge at or after both I[j] + L and T[j−1] + 1. After the last transfer, store and commit take two edges. Counting from zero gives T[31] + 3 clocks.

Taking the earliest values at every step gives a lower bound by induction. Later inputs cannot move the next ready edge earlier. The calculation does not choose slots. From a fresh alternating stream, the preferred slot was last used two issues ago and its next key was used P issues ago. Those are exactly the credit and reuse constraints. The alternate slot cannot beat either bound. This also works after reset when the prior stream alternated and the preference survives.

For rotation the oracle first predicts the earlier job from the input parameters, removes service on the reset edge, keeps only issues strictly before reset and carries all their transfer times forward. It checks every issue and transfer against C++. For fixed priority it uses the validated prior transfer times and checks the inequality. An arbitrary history may leave the earliest available key in a busy slot. The bound need not be attainable for such a history.

## How many bits are enough?

Sweep four masks (1, 10, 11000, 11100000), three flight times (1, 2, 4), five reset settings (initial only or one more at 22, 25, 26, 28) and eleven guard lengths (1, 4, 8, 13, 15, 16, 20, 26, 29, 30, 32). Each of the 660 workloads runs with both policies at widths 0 through 3. The two signed outputs are −77441 for initial reset only and −77314 with an extra reset.

The floor removes the address constraint while preserving the two credits, flight and ready pattern. Old traffic drains before reload finishes throughout this grid. The two policies give the same minimum width in every group.

| Smallest width reaching the floor | Logical entries per tag | Workloads |
|---:|---:|---:|
| 0 | 2 | 49 |
| 1 | 4 | 81 |
| 2 | 8 | 155 |
| 3 | 16 | 270 |
| No tested width | — | 105 |

Try **Capacity limit** with one-clock flight and no extra reset. With 16 keys and a guard of 15, the first key returns at 18 and expires at 33, just in time for the 17th issue. Increasing the guard to 16 adds a clock, moving runtime from 52 to 53.

Of 2,640 comparisons, rotation wins 14, ties 2,617 and loses 9. Each loss has one additional request before reset. Fixed meets its conditional bound in 2,626 runs. Rotation meets its own in all 2,640. These are counts on a selected grid. The analysis assumes FIFO service and a single tag. Variable flight, multiple tags, injected copies and fragmented bank rounds can change the order and require a separate argument.

## Where the proof breaks

The [reordering regression](../tests/test_rotation.py) gives a three-read counterexample to using transfer times in issue order when flight varies. Set the guard to two clocks and use zero sequence bits. Odd edges have four clocks of flight and even edges have one.

| Edge | Receiver action |
|---:|---|
| 17, 18 | Issue slot 0, then slot 1. |
| 19 | Accept slot 1. Its guard begins while the reply waits for slot 0. |
| 21 | Accept and collect slot 0. Its address expires at 23. |
| 22 | Collect slot 1 and immediately issue it again. Its guard expired at 21. |

Applying step 3 with the first issued read's return would predict 21 + 2 = 23 as the earliest third issue. The legal issue at 22 disproves that extension. The earlier transfer belongs to the second issue. This case is outside the constant-flight grid.

## Reproduce

Use C++17, Python 3 and Node.js from the project root.

```sh
make all build/guard-test
./build/guard-test
python3 -B examples/rotation_study.py --capture 11000 2 26 29 2 fixed > fixed.json
python3 -B examples/rotation_study.py --capture 11000 2 26 29 2 rotate > rotate.json
python3 -B examples/rotation_study.py --capture 1 32 22 8 1 rotate > drain.json
python3 -B examples/rotation_study.py --check
python3 -B -m unittest discover -s tests -p test_rotation.py -v
node tests/rotation.cjs
```

The capture arguments are mask, flight, extra reset (0 means none), guard, bits and policy. In the drain example reload permits issue at 39 but the final cancelled transfer arrives at 50. The replacement job can issue on that same edge. The [tests](../tests/test_rotation.py) also enumerate all 64 slot assignments for six reads in 108 short fixtures, check corrupted priority traces and reject invalid configurations.

In the CSV, prefix counts are reads issued before the extra reset. The first shift is the first one-based term with a different issue or return time, or zero if none. The example generator checks operand residency, address ownership, stores and the signed result before writing a row.

For variable flight, [issue replay](LAUNCH.md) separates chronological transfers from ordered collection and checks the 22 versus 23 counterexample.
