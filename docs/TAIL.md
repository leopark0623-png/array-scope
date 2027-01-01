# Moving the last publication

[Open the offline replay](../tail.html) after downloading the project. Choose **Replay 610 → 608**, then move the decision delay from zero to two. Leave the next request eight clocks after the fixed publication to see who pays for the earlier result.

## Why wait until the end?

The [table lookup](STORE_BOUND.md#when-the-phase-changes-during-a-batch) can choose a poor schedule even when its data arrives on time. At gap 6, input phase 6 and the later reader request, shift the input grant by +1 after job one. Delaying the middle publication from 506 to 513 moves the next read from 511 to 523. The batch finishes at 626 instead of 610.

The [C++ gate](../src/tail_gate.hpp) leaves jobs one and two alone. In this case they publish at 146 and 506. The final store lands at 606 and the observed handshake becomes eligible at 608. The result can publish at 608, 609 or 610 with zero, one or two clocks of decision delay. The fixed slot stays available throughout. The gate reads the current clock phase and the final armed signal. It needs no phase forecast or schedule ROM. Determining that a job is terminal requires a known batch boundary.

## Keeping the slot budget

The fixed offsets are 2, 10, 18 and 26 in each aligned 32-clock frame. Earlier opportunities are immutable. For slot number i from 0 to 3, the earliest new offset x must satisfy two conditions.

- Keep the grant inside its frame, so x is at least zero.
- Reach the next frame with at most 4 − i intervals of at most nine clocks each. This requires x + 9(4 − i) ≥ 32.

The gate advances the next slot only when both conditions hold and the decision is available. The maximum advances are 2, 5, 4 and 3 clocks. After advancing by d, the gate spaces the next d intervals nine clocks apart. Each interval returns one clock of the advance. For example, moving offset 10 to 5 yields offsets 2, 5, 14, 23 in that frame, followed by 0, 9, 18, 26. The long gap across the boundary is nine clocks. The smallest intervening gap in this example is three.

This rule assumes **aligned** frames. Across sliding 32-clock windows the count ranges from three to five. Requiring exactly four in every sliding window would force the entering and departing bits to match on each step, making any one-off change impossible.

## Measured in simulated clocks

Each row compares the same synthetic inputs to the fixed grid. Savings are sums of changes in the final publication clock across separate runs. The three savings columns vary the time from eligibility until a decision is available. Early results assume a same-clock decision. Physical timing and area are unknown.

| Input change | Cases | Faster / tied / slower at zero delay | Saved at 0 | Saved at 1 | Saved at 2 |
|---|---:|---:|---:|---:|---:|
| None | 2,240 | 1,342 / 898 / 0 | 3,902 | 3,155 | 2,333 |
| ±1 after job one | 624 | 427 / 197 / 0 | 1,290 | 1,055 | 779 |
| ±1 after job two | 624 | 425 / 199 / 0 | 1,264 | 1,028 | 757 |
| ±2 after job two | 624 | 417 / 207 / 0 | 1,248 | 1,023 | 764 |

The prior shared lookup saved 4,017 clocks with steady inputs but lost to fixed spacing on 44 of the 624 first-boundary shifts. The terminal policy gives up 115 aggregate clocks on steady inputs even at zero delay. The last two rows test a different transition boundary. Changed inputs cover gaps 1 through 12, every initial phase and two reader start times. Shifts wrap modulo the period, so some short periods repeat the same traffic.

## A following client can lose

In the 608 example the adjusted grid offers 608, 617, 626. The fixed grid offers 610, 618, 626. An independent request arriving at 618 misses the opportunity at 617 and waits until 626. Across 32 eligibility offsets at zero delay, place one such request at each clock strictly after the fixed service through clock 127, with eligibility in clocks 32–63. Of 2,432 comparisons, 90 delay that client by up to eight clocks. This is a gate-level probe. The stream stops at final publication, and a separate continuous gate trace covers recovery. No overlapping batches were simulated. The default policy stays fixed.

## Reproduce

Run from the project directory with Make, C++17, Python 3 and Node.js.

~~~sh
make tail-check
python3 -B tests/tail_policy.py
make slot-rom-check
~~~

The [driver](../tests/tail_policy.py) calls the existing C++ stream in the dedicated slot-ROM build. It checks products using unbounded integer arithmetic and compares reader ownership, release, first reads, last stores and the first two publications against the fixed run. The [tests](../tests/test_tail_policy.py) reconstruct the fixed runs with the independent Python transfer calendar. A separate recursive search tries grant and idle continuations subject to the frame count and gap limits, with fixed service restored by clock 128. It checks earliest service over all 32 offsets, delays 0 through 8 and the disabled control. The UI replays captured gate traces. The Node test checks its handlers in a mock DOM. Browser layout and RTL remain unverified.

## Two batches on one clock

Open the [two-batch replay](../batch-recovery.html) and select **Lose 16 clocks**. These events come from six actual matrix products in the C++ model. Each batch starts with cold data and an eager reader. The publication gate carries its recovery state across the boundary. The probe advances it once on every clock, including idle clocks, and rotates the next stream's read and write masks to retain their absolute phases. Only batch A can advance its last publication. The reader must finish before the middle publication in each batch.

### How four clocks saved become sixteen lost

Batch A has write gap 2 and read phase 2 of 4. After two idle clocks, batch B starts with a scalar product. Its input is available every five clocks at phase zero. Its write port is always ready.

| Absolute clock | Fixed | Early | Spacing guard |
|---|---:|---:|---:|
| A finishes | 242 | 238 | 240 |
| B first input | 245 | 245 | 245 |
| B first eligible publication | 257 | 257 | 257 |
| B first publication | 258 | 265 | 258 |
| B middle input | 260 | 270 | 260 |
| B middle publication | 378 | 394 | 378 |
| B final input | 380 | 395 | 380 |
| B finishes | 410 | 426 | 410 |

Early publication moves the next opportunities to 247, 256, 265 and 274. At 257 the scalar has just missed 256. That wait shifts the first input of the middle product by ten clocks. Two further waits leave the pair sixteen clocks behind. The spacing guard limits the advance to two clocks, restoring service at 258.

### Choosing a limit before launch

Let t be A's early finish, d the number of clocks borrowed, h the guaranteed idle clocks and s the minimum separation of B's input grants. B needs two operand bytes, one compute clock, four store bytes and the observed handshake. Its earliest eligibility is t + h + 8 + s. The last displaced fixed slot is at t + 9d − 8 for positive d. Requiring eligibility strictly after that slot gives the cap

~~~text
d ≤ min(5, floor((h + 15 + s) / 9)).
~~~

The idle guard sets s to one. The spacing guard uses the supplied minimum, which the probe checks across the mask wrap as well as within the period. The cap restricts the earlier frame rule. It does not predict B's phase. If the contract is unknown, leave borrowing disabled. The bound protects B from displaced publication slots. It does not establish that an earlier launch improves every workload.

### Sweep and cost

The [driver](../tests/batch_pair.py) sweeps A write gaps 1 through 8 with all phases of a read period twice the gap. B uses read periods 1 through 6 with all phases. Each of 1,512 pairs runs with 0, 1, 2, 10, 11, 20 and 29 idle clocks. Each policy uses the same 10,584 synthetic cases, zero selector delay and the fixed grid as reference. Savings sum the differences in B's absolute finish time across independent pairs.

| Policy | Faster | Tied | Slower | Worst loss | Net clocks saved |
|---|---:|---:|---:|---:|---:|
| Early | 1,470 | 9,003 | 111 | 16 | 15,296 |
| Idle guard | 1,047 | 9,537 | 0 | 0 | 11,784 |
| Spacing guard | 1,150 | 9,434 | 0 | 0 | 12,920 |

With no idle clocks the spacing guard saves 1,296 clocks across the sweep, versus 672 for the idle guard. Both avoid the 25 slower pairs seen with unrestricted borrowing. The result depends on a known scalar first job, disjoint batches, periodic grants and fresh stream state. There is no measured chip throughput or area result. The default policy is unchanged.

Run the following from the project root.

~~~sh
make batch-recovery-check
python3 -B tests/batch_pair.py
python3 -B tests/batch_recovery_page.py --write
~~~

The [independent check](../tests/test_batch_pair.py) reconstructs transfers and reader timing in absolute time, searches feasible publications and enumerates displaced slots. It compares all six publication times, first reads, last stores, reader releases and integer products. It tests delayed decisions, spacing violations and malformed requests. The final command regenerates 147 offline captures for one A configuration. The Make target checks the page against the stream and tests the controls with Node in a mock DOM.
