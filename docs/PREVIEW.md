# How much advance notice of a receiver stall helps?

A read can use one of two credits now or leave it free for a later launch. A fast reply can still get stuck behind a closed receiver. How much of the delay could a controller avoid if the receiver announced its stalls in advance?

Open [Advance notice](../preview.html) locally. Select family 15 and move the slider from four to five. At clock 3, both receivers accept replies. Both will also accept them at clocks 4 through 7. **Clock 8 is the first difference.** RX 2 will hold a reply there. With five future bits the controller can wait now for RX 1 and issue now for RX 2, even though it still cannot tell which memory it has.

| Memory flight pattern | Receiver pattern | Best with both schedules known | Four future bits | Five future bits |
|---|---|---:|---:|---:|
| 4-1-2 | 1 | 14 | 16 | 14 |
| 4-1-2 | 111100 | 14 | 16 | 14 |
| 4-1-4 | 1 | 14 | 16 | 14 |
| 4-1-4 | 111100 | 16 | 16 | 16 |

All entries are simulated completion times in clocks. The slowest run still takes 16 clocks. The largest gap to each run's own best schedule falls from two clocks to zero.

## Experimental controls

The [generator](../examples/preview_study.py) crosses four configurations, five pairs of memory schedules and six pairs of receiver schedules. Each family contains the four possible memory and receiver combinations. The controller knows this set and the shared starting history. The actual combination stays hidden. There are no probabilities.

Each run computes a signed 8-bit dot product with four or eight terms, two read credits, ordered collection and a guard on tag reuse. The [CSV](../examples/preview.csv) gives the guard in clocks, sequence width and slot selection rule. Every run resets at clock zero. A nonzero reset column adds a second reset just after the first launch. Its stale reply drains one clock later.

For a job of length n, the first decision is at t = 1 + n/2 + reset. Memory flight values start at t and READY patterns start at t + 1. Earlier entries are all ones. Tile each pattern to the end of its 64-entry table and repeat the table. A flight value is indexed by launch clock. A READY bit permits transfer only if a reply is present.

## Finding and executing a policy

1. For each combination separately, [breadth-first search](../verify/launch.py) finds the earliest last collection with full knowledge of both tables. Completion includes three further clocks in these fixtures. Immediate issue supplies a feasible bound.
2. [Search](../verify/preview.py) for the smallest integer slack that works for all four combinations. Each deadline is that combination's optimum plus the same slack. Binary search is valid because a schedule meeting a tighter deadline still meets a looser one.
3. On each clock, partition the remaining possibilities by the offered slot (including a held reply or no offer), current READY and the next k READY bits. Full preview reveals one entire period. Process transfer and ordered collection before the issue decision. Within one observed history, one legal action must work for every remaining possibility. Try issue before wait when both work. A blocked clock still contributes an observation. Memoize continuations and discard paths with more outstanding and unissued terms than remaining collection clocks.
4. Replay each wait list through the C++ CLI and reconstruct a single decision tree from observed prefixes. Reject conflicting actions. The [C++ driver](../tests/preview.cpp) then steps that same tree in all four runs, checking eligibility and choosing actions directly at the port. It receives no memory table through the controller interface. Every parsed trace must equal the corresponding manual replay, including the signed result, wire activity and issue decisions. An unknown branch fails the test.

## Results and limits

Across 120 synthetic families, 53 have zero worst gap with current READY alone. Full READY knowledge helps 18 families, closing the gap completely in six. **61 retain a positive gap** even with the entire receiver table visible. In family 11 the gap drops from three clocks to one. Family 101 retains seven clocks after reset. The two memories can require incompatible decisions before their replies distinguish them.

Six future bits attain the full READY score throughout this grid. Seven suffice to distinguish the receiver patterns at the first decision by construction. These are results for a selected finite set of short jobs. The search optimizes the largest excess over the individual optima. It makes no guarantee about average completion or rates on other workloads.

The [independent test](../tests/test_preview.py) enumerates complete launch calendars within the feasible bound for all 60 four-term families. It joins calendars only when observations differ by the first differing action. It verifies all 540 scores and rejects one clock less wherever the score is positive. Eight-term cases use search and executable witnesses without an independent exhaustive optimality check.

Future READY is a hypothetical information budget. The study assumes exact forecasts and free lookup. The controller is a software test fixture for these schedules. Immediate issue remains the default. The model provides no RTL timing, synthesis area or physical measurements. Search accepts up to 16 worlds, requires greedy completion within 128 clocks of the start and bounds the deadline horizon below 192 clocks. The driver caps trees at 512 edges. Manual replay separately allows 512 waits.

## Reproduce

From the extracted project directory, use a C++17 compiler, Make, Python 3.10+ and Node.js for the viewer test.

```sh
make build/arrayscope build/preview
python3 -B examples/preview_study.py --capture 15
python3 -B examples/preview_study.py --check
PYTHONPATH=.:tests python3 -B -m unittest test_preview
node tests/preview.cjs
```

The capture lists completion times and wait clocks in the row order above. The full check runs 120 × 9 × 4 = 4,320 closed-loop trials, including repeated outcomes, and regenerates both static artifacts in memory for byte comparison.
