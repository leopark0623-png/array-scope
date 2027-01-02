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

## Matrix launch under stalls

[Replay the two failures](../batch-recovery.html#shape). The scalar experiment leaves a question open. Once the publication grid has recovered, can a head start still hurt a matrix? Here is a cold 3 × 2 by 2 × 3 product on the 2 × 2 mesh. A uses write gap 3 and read phase 4 of 6. After 11 idle clocks B reads on `10000` and writes on `10`, indexed from absolute clock zero. Its reader is always ready.

| Absolute clock | Fixed | Shape limit | Launch guard |
|---|---:|---:|---:|
| A finishes | 314 | 311 | 314 |
| B first read | 330 | 325 | 330 |
| B1 last store | 454 | 458 | 454 |
| B1 eligible | 456 | 460 | 456 |
| B1 published | 458 | 466 | 458 |
| B2 published | 602 | 610 | 602 |
| B3 published | 642 | 658 | 642 |

The shifted grid rejoins the fixed grid at 338. Both eligibility clocks fall well after recovery. The earlier read changes how tile loads and stores overlap. The last write now misses the cutoff for 458. B2 and B3 then see different input phases. A second example with bursty reads and unrestricted writes ends at 426 instead of 418. In that case the guard still advances A from 242 to 239 because the first available read is 243 either way.

### Decision and cost

The [C++ gate](../src/tail_gate.hpp) can use a descriptor supplied before A. The [driver](../tests/commit_batch.cpp) checks it against B's first dimensions and unrotated masks. A mismatch fails the experiment. Let A propose clock `t`, advancing by `d` with `h` idle clocks. For B1 of shape M × K by K × N, let `s = min(M,2) + min(N,2)`. The first tile needs `R = K*s` operand bytes and a wave of `K+s-2` clocks. All `W = 4*M*N` result bytes follow that wave. At one byte per clock, let r and w be the shortest circular gaps between input and output grants, including the wrap.

* The first read can occur at `t+h+1`. Count the remaining reads, the wave, one clock to the first store, remaining stores and two clocks to observed eligibility. This gives a lower bound of `t+E`, where `E = h+4+(R-1)*r+(K+s-2)+(W-1)*w`.
* For positive d, the last displaced fixed slot is `t+9*d-8`. Requiring it strictly before eligibility caps d at `min(5, floor((E+7)/9))`. The existing frame and grant constraints still apply.
* For multiple tiles, also reject an advance if **any** input grant falls in `[t+h+1, t+h+d]`. This keeps the first accepted read unchanged. A fresh stream has no stored result or earlier panel to process in that interval. Single-tile jobs use the shape limit alone.

The extra check needs a known read calendar and up to five bit inspections per candidate. One can lose a profitable early launch by declining to change the first read. This is a zero-delay scheduling experiment. Hardware timing, storage area and power remain open.

### Reproduce and interpret

~~~sh
make shape-recovery-check
python3 -B tests/shape_sweep.py
~~~

The [synthetic sweep](../tests/shape_sweep.py) crosses five A configurations, eight B1 shapes, eight read masks, five write masks, three reader masks and three idle intervals (0, 2, 11). Both batches start cold and each runs three products. Only A can borrow a publication slot. B's reader holds the first result and can compete for the output port during the third product. For each of 14,400 pairs compare against fixed publication. The producer finishes at B3 publication. The pair finishes at the later of that clock and B1 reader release. Savings sum independent differences, in model clocks.

| Policy | Producer slower | Producer savings | Pair faster | Pair slower | Worst pair loss | Pair savings |
|---|---:|---:|---:|---:|---:|---:|
| Unrestricted | 33 | 29,048 | 2,848 | 39 | 16 | 29,222 |
| Scalar spacing | 3 | 21,384 | 2,082 | 9 | 16 | 21,500 |
| Shape limit | 6 | 27,360 | 2,668 | 12 | 16 | 27,534 |
| Launch guard | 0 | 16,424 | 1,597 | 0 | 0 | 16,424 |

The [independent Python check](../tests/test_shape_sweep.py) searches candidate clocks and explicitly enumerates displaced opportunities. It finds the next grant from both starting times, reconstructs accepted transfers and releases, and checks event clocks and signed results against C++. The suite also exercises all 100 supported first-product shapes with continuous service and a one-clock selector delay, rejects invalid descriptors and checks both offline examples. Node tests the controls in a mock DOM.

Zero losses apply to this sample. The later two products are fixed, masks repeat, batches share no warm state, and the test stops after draining one reader. The default stream policy is unchanged.

## When the reader finishes last

[Replay the missed grant](../batch-recovery.html#drain). Leave the reader period at 23 and phase at 22. A uses gap 3 and phase 4, followed immediately by three scalar products with continuous input and write grants. The reader holds the first result until it transfers. It is eligible at clocks 321, 344 and 367.

| Absolute event | Fixed | Launch guard | Phase + drain |
|---|---:|---:|---:|
| A publishes its last result | 314 | 313 | 314 |
| B1 publishes | 330 | 322 | 330 |
| B3 stores four bytes | 350–353 | 342–345 | 350–353 |
| Reader receives B1 | 344 | 367 | 344 |
| B3 publishes | 362 | 354 | 362 |
| Both finished | 362 | 367 | 362 |

The first available reader request in both executions is at 344. With the launch guard, B3 wins the shared port that clock. Fair arbitration protects the next eligible request, which is 23 clocks away. Looking only at B3 would report an eight-clock improvement. The complete pair loses five clocks. Select **Read every clock** to see the same advance save eight clocks.

### Predict the first publication, then compare phases

The [C++ selector](../src/tail_gate.hpp) still enforces the matrix recovery bound and keeps the first read fixed for a multi-tile B1. For a single tile, no other tile can prefetch and no previous reader is active. This permits an exact prediction on the cold one-byte bus.

1. For both the proposed and fixed end of A, find the K(M+N)-th input grant starting one clock after the idle interval. Skip complete mask periods, then scan at most one period.
2. After the M+K+N−2 wave clocks, take the next 4MN write grants. Round the last store plus two clocks up to the next publication slot, including an exact hit. Recovery has already displaced its last relevant slot before eligibility.
3. If B1 publishes at the same time, the remaining work starts in the same state. If B1 gains clocks, require the gain to preserve the input, write and reader patterns under cyclic rotation. The publication grid already repeats every eight clocks. B2 and B3 then see the same sequence of grants relative to B1.
4. The drain variant relaxes only the reader condition. In **both** schedules, all MN reader words must transfer in clocks 0 through 3 relative to B1 publication. Even the smallest B2 needs two input bytes and one compute clock before storing at offset 4. Finishing at offset 4 is too late to use this exception.

This is an optional scheduling experiment. It needs advance knowledge of three periodic masks of up to 64 bits each. The mask scans and divisions have zero modeled decision delay in the main comparison. No area, clock rate or physical latency has been measured. The default stream policy is unchanged.

### Results with variable successors

The [driver](../tests/drain_sweep.py) crosses three A schedules, four single-tile B1 shapes, five B2/B3 shape pairs, seven input masks, five write masks, four reader masks and three idle intervals. The slower readers include one opportunity every 23 clocks and two adjacent opportunities every 42 clocks. These 25,200 synthetic pairs extend the earlier experiment with different successors and reader timing. Each row compares with fixed service on the same pairs. Completion means the later of B3 publication and the last accepted B1 reader word.

| Policy | Slower producers | Faster pairs | Slower pairs | Worst pair loss | Net pair clocks saved |
|---|---:|---:|---:|---:|---:|
| Launch guard | 12 | 4,045 | 177 | 41 | 42,555 |
| Align all three masks | 0 | 175 | 0 | 0 | 1,400 |
| Align or drain reader | 0 | 180 | 0 | 0 | 1,440 |

In 165 of the 177 losses the producer was on time or early. The conservative check gives up most aggregate savings. Matching indefinitely can reject an advance even if the differing grant would occur after all work has finished. Zero observed losses are specific to this sample.

~~~sh
make drain-check
python3 -B tests/drain_sweep.py
python3 -B tests/drain_page.py --write
~~~

The [test](../tests/test_drain_sweep.py) uses the full transfer calendar for B1 and searches rotational periods independently. It checks all six publication times, first reads, final stores, signed products and both reader traces. In the [C++ harness](../tests/commit_batch.cpp), `--drain-pair` adds a bar followed by local clock and acceptance pairs for every eligible reader request, including losses. Modes 4 and 5 require B's unrotated reader mask after the two bus masks. The harness rejects a mismatch. Other checks cover 64-bit patterns, delayed decisions, multi-tile fallback and 528 offline captures, one per reader phase for periods 1 through 32. Node exercises the controls with a mock DOM. The last command refreshes only the reader data in the offline page.

## Finite lookahead

[Open the comparison](../lookahead.html). The phase and drain check can reject an advance because of a grant that occurs after the reader has finished. A bounded forecast can decide using the actual work left. We keep two separate deadlines, B3 publication and B1 reader completion. Improving one cannot excuse missing the other.

### An 83-clock gain and a 41-clock loss

Choose two scalar successors with two idle clocks. In the gain example B1 has shape 2 × 1 × 2. The reader can accept two words every 42 clocks. The launch guard moves A from 314 to 311. B1 becomes visible at 370 instead of 378. The reader catches clocks 376 and 377, then finishes at 419. With fixed publication a store wins at 418 and the fourth word arrives at 502. The previous phase check finishes the pair at 502 too. Lookahead accepts the advance and saves 83 clocks, even though B3 publication improves by only 16.

Switch to the worst launch delay in the same group. A store takes clock 292. The last word slips from 335 to 376, despite B3 finishing at 314 instead of 322. Lookahead rejects that advance. Both examples use the same reader pattern.

### What the selector knows

The [C++ driver](../tests/commit_batch.cpp) passes two more M, K, N triples after the reader mask in mode 6 of `--drain-pair`. Both shapes must match the actual jobs. These six dimensions are known before A starts. No operand values or future handshakes are read from a completed simulation.

* The [gate](../src/tail_gate.hpp) retains the original grid recovery bound. A multi-tile B1 still preserves its first read. For a single-tile B1, compute the fixed and candidate publication clocks. Equal clocks or a shift that preserves all three calendars let us reuse the earlier phase argument.
* Otherwise, follow B2 and B3 while each fits on one tile. Jump to the next read or write opportunity using the periodic masks. The reader has at most four words. When a store wins a collision the reader owns its next eligible opportunity, even across products. A protected reader consumes that clock. The store must request again.
* Each single-tile product writes up to 16 bytes. Across both products the merge processes at most 32 writes and eight eligible reader requests per schedule. Every lost reader request is followed by a protected grant. These event counts exclude the cost of scanning masks, computing grant positions and retrying later candidates.
* Stop at a multi-tile product. Require both readers to finish before the earliest possible store, with the candidate reader no later than the reference. The first input must occur at the same clock or earlier by a multiple of eight that preserves both bus masks. The first tile must load its operands and execute its wave before storing. Ignoring competing prefetches gives a lower bound on that store time. Subsequent traffic can then follow the same shifted schedule. If these conditions fail, decline the candidate.
* If both later products fit on one tile, check their predicted final publication and reader release directly against fixed service.

### Same inputs and deadlines

The [sweep](../tests/lookahead.py) uses the same 25,200 synthetic pairs as the reader experiment above. Each comparison starts with fresh batch state. Savings are summed differences from fixed publication at zero selector delay.

| Policy | Faster pairs | Slower pairs | Worst loss | Net clocks saved |
|---|---:|---:|---:|---:|
| Launch guard | 4,045 | 177 | 41 | 42,555 |
| Phase + drain | 180 | 0 | 0 | 1,440 |
| Finite lookahead | 939 | 0 | 0 | 12,408 |

Of the 12,408 clocks, 10,656 come from the one group of successor shapes where both later products are scalars. This workload dependence matters. The approach remains conservative for overlapping tiles. Aggregate savings do not predict hardware speedup.

~~~sh
make lookahead-check
python3 -B tests/lookahead.py --write
python3 -B tests/lookahead.py --delays
~~~

The [independent test](../tests/test_lookahead.py) searches eligible A clocks and scores them with a full Python transfer calendar. It checks the selected clock, six signed matrix products, first reads, last stores, publications and every eligible reader request against C++. A separate seeded sample varies 384 inputs across four idle and delay combinations. A regression forces a store win at 335, a protected read at 336 and the next write at 342. Reusing 336 would incorrectly reject clock 238 for A. The dashboard contains 15 comparisons and 30 captured replays. Node checks the controls in a mock DOM. The second command regenerates the embedded data.

### Decision latency

The last command delays selection after A becomes eligible and reruns every pair against fixed service. These are imposed budgets for the selector, with the periodic service masks unchanged.

| Decision delay (clocks) | Faster pairs | Slower pairs | Net clocks saved |
|---|---:|---:|---:|
| 0, 1 or 2 (each) | 939 | 0 | 12,408 |
| 4 | 626 | 0 | 7,858 |
| 8 | 0 | 0 | 0 |

By eight clocks the fixed grant has already arrived. The model has no synthesis result showing that the predictor can run within the useful window. The policy remains optional.

## Tile forecast

[Step through four captured cases](../tile-forecast.html) · [C++ gate](../src/tail_gate.hpp) · [Independent tests](../tests/test_tile_forecast.py)

A write from the current tile needs two ports. It competes with the next tile's operands on the data bus and with the B1 reader on the output port. At clock 418 in **Two protected reads**, the write wins both. Each denied read has priority at its next eligible slot. At 419 either read can veto the write, and both can proceed together. Treating this as a single queue would serialize them.

### What the gate knows

Mode 7 of `build/slot-rom --drain-pair` takes the same two suffix descriptors as mode 6. For a single-tile B1, it retains the recovery cap and phase shortcuts. For a changed phase it compares early and fixed service through B2 and B3, allowing an advance only if neither B3 publication nor B1 reader release moves later. A multi-tile B1 still uses the first-read guard. This policy protects the two endpoints for this finite workload. Intermediate B2 publication has no separate deadline.

* A cold 2 × 2 mesh with two cached panels loads K(h+w) bytes for the first tile of height h and width w. It starts prefetch on the first compute clock. A horizontal step replaces B, a row turn replaces A. The last column may be only one lane wide.
* After K+h+w−2 compute clocks, each tile writes 4hw bytes. The event loop jumps to the next eligible input, store or reader clock. Denied transfers consume a slot. Only the reader's priority can carry between products. A tile waits for both stores and prefetch before the next wave.
* At most six tiles per product give a loose bound of 20 initial bytes, 50 more input bytes and 80 writes. Every visited arbitration clock advances at least one request. The reader needs at most four words across both products. This bounds transfer work, but each grant search can still inspect a mask of up to 64 bits. The predictor assumes all three periodic masks are known and stable.

### Same 25,200 synthetic pairs

Finish is the later of B3 publication and the final read of B1. Savings sum fixed finish minus policy finish in simulated clocks. Every row uses the same matrices, masks and idle intervals of 0, 2 and 11 clocks.

| Policy | Faster | Slower | Net clocks saved |
|---|---:|---:|---:|
| Launch only | 4,045 | 177 | 42,555 |
| One-tile forecast (mode 6) | 939 | 0 | 12,408 |
| Tile forecast (mode 7) | 3,816 | 0 | 44,012 |

The launch-only rule sometimes sacrifices the reader to finish the producer sooner. In **41 clocks at risk**, B3 moves from 410 to 402 but the last read slips from 419 to 460. Mode 7 declines the advance. In **50 clocks saved**, the final read moves from 436 to 367 and B3 becomes the bottleneck at 386.

An earlier load can also buy nothing. In 8,523 of 13,377 pairs with different first B1 loads, B1 still publishes on the same clock. For a stricter check, compare the first eligible B2 store time and counts of accepted operands and reader words immediately before it. At that point no B2 write has created arbiter debt. Of 15,120 multi-tile B2 cases, 2,938 start loading at a different clock and **none** converge by this test. A separate 3,924-pair control uses full read masks and one write slot every 10, 11, 12, 15, 17, 21 or 23 clocks at every offset. Here 60 of 588 changed starts converge. In **No net gain**, first reads at 283 and 291 lead to identical B2 transfers from clock 303 onward. Both finish at 698.

| Imposed decision delay | Faster | Slower | Net clocks saved |
|---|---:|---:|---:|
| 0, 1 or 2 clocks each | 3,816 | 0 | 44,012 |
| 4 clocks | 2,423 | 0 | 26,974 |
| 8 clocks | 0 | 0 | 0 |

These experiments impose a delay after A becomes eligible. They give no evidence that a circuit could execute this search in that time. Savings are aggregate cycle differences, with no measured hardware speedup, synthesized area or guarantee for untested masks or longer streams.

### Reproduction

~~~sh
make tile-forecast-check
python3 -B tests/tile_forecast.py --delays
python3 -B tests/tile_forecast.py --write
~~~

For a single-tile B1 the C++ harness replays the selected suffix against the stream trace, comparing the clock and direction of every accepted data beat, both publications and reader completion. Publication handshakes are excluded from the byte stream. The Python reference reserves output slots and overlays prefetch independently. It searches legal advances in order through the first safe choice and compares all six publications, first loads, final stores, signed results and reader opportunities. A 400-case seeded set covers all 100 supported shapes in each suffix position across four idle/delay settings. The dashboard uses Python B2 slots and C++ reader events. The test regenerates the data in memory and checks for drift. Node tests interactions with a mock DOM. The final command refreshes the embedded data after intentional changes.

## Decision work

[Explore the budget](../decision-work.html) · [Grant index](../src/grant_index.hpp) · [Sweep](../tests/decision_work.py) · [Boundary tests](../tests/test_decision_work.py)

The tile forecast has only a few clocks to act. A decision can still involve thousands of mask probes. This experiment keeps the same candidate order and limits the work spent deciding whether to advance A. If the next operation would exceed the budget, the gate drops the entire advance. It makes no further attempts for that pair. Only a completed, accepted trial can modify the publication grid.

### Two searches

The scan counts the grants in one period on every query, skips whole periods, then walks to the requested grant. For phase equivalence it compares pairs of bits until a mismatch or a complete rotation.

The index stores the count of grants strictly before each phase (rank), the position of each grant (select), and the shortest repeating period. If the mask has width W and G grants, the nth grant at or after t has zero-based ordinal `q = rank[t % W] + n - 1` relative to the start of the current period. Its clock is `(floor(t/W) + floor(q/G)) * W + select[q % G]`. This includes the current slot when ready. A shift preserves the mask if divisible by the shortest period. The three masks occupy six 64-byte arrays plus nine integer metadata fields in the index objects. Both test modes reserve this capacity. Only the indexed mode builds the tables.

A work unit is one bit probe, one rank/select or period lookup, or one visit to the forecast's event loop, including initial multi-tile loads. A single-tile skip over remaining writes counts as one loop visit. Two reads in a mask comparison cost two probes. Candidate filters, configuration, index construction, arithmetic, logging and post-run replay are outside the budget. The metric weights unlike operations equally. It cannot predict circuit delay, area, power or host runtime. The scan is a specific baseline that recounts grants on every query. Frequently changing masks could erase the advantage of precomputation.

### Results

The same 25,200 synthetic pairs as the tile forecast use a shared limit per pair. Savings compare the later of B3 publication and the final B1 read against fixed service. The gate also checks each endpoint separately. No endpoint regression occurred in the tested schedules. The imposed delay is independent of the work limit.

| Decision delay | Work limit | Scan savings | Indexed savings | Scan cutoffs | Indexed cutoffs |
|---:|---:|---:|---:|---:|---:|
| 0 | 512 | 11,242 | 36,277 | 4,103 | 1,178 |
| 0 | Full | 44,012 | 44,012 | 0 | 0 |
| 4 | 512 | 7,206 | 22,325 | 2,584 | 722 |
| 4 | Full | 26,974 | 26,974 | 0 | 0 |

At zero delay, full search takes 5,450,112 mask probes versus 1,478,214 indexed probes. Both visit 596,325 events. Of 2,074,539 total indexed units, 319,916 go to rejected candidates. The largest per-pair cost drops from 10,038 to 2,756. With a limit of 512, scanning uses 2,747,226 units across the sample and indexing uses 1,767,660. Savings are aggregate simulated clocks, not a speedup factor.

* **Last gain.** The smallest tested integer limits retaining all finish-time savings are 2,977 for scanning and 767 for indexing. At 766 the indexed forecast runs out on the last of 216 event visits after 551 probes. The affected pair finishes at 578 instead of 570. At 767 there are still 173 cutoffs. Equal aggregate savings do not imply identical publication times.
* **Rejected work.** In a different pair, clocks 311 and 312 each consume 380 indexed units and fail the deadline check. The successful candidate at 313 requires eight more. A limit of 767 forces publication at 314. Only 768 permits 313. This pair has no finish-time gain from advancing A.

### Reproduce

~~~sh
make decision-work-check
python3 -B tests/decision_work.py --delay4
python3 -B tests/decision_work.py --write
~~~

The last command refreshes the embedded plot after intentional changes. The CLI uses `build/slot-rom --work-pair` with mode 7 descriptors and two extra integers after the suffix shapes, a nonnegative limit and an index flag (0 or 1). The second result line adds trial records between the colon and the reader trace separator. Each record contains the candidate clock, probes, event visits and outcome (−1 exhausted, 0 rejected, 1 accepted).

The chart groups full traces by cost and finish gain. For each limit, a trace exceeding it spends exactly that limit and contributes zero savings. Otherwise it follows full search. The sweep reruns both methods at 512 and compares transfer schedules and partial logs with that rule. Tests cover the last useful unit, mixed shapes, malformed descriptors and a direct walking reference for grant selection, including every nonempty mask up to ten bits and single-grant masks of length 64. Node exercises chart controls using a mock DOM. The thresholds describe these fixtures only.

## Grant reuse

[Compare arrival orders and repeated fixtures](../grant-reuse.html) · [C++ index and cache](../src/grant_index.hpp) · [Experiment](../tests/grant_reuse.py) · [Checks](../tests/test_grant_reuse.py)

The earlier 65.7% reduction covers **decision work only**. Once construction is included, the cheapest decision can be the most expensive part of a larger strategy. A simple alternative counts the grants in each mask once per pair, then walks the residual period on each query.

### What survives between pairs

Each matrix pair still starts cold. Only the reuse method keeps state between pairs, one immutable table and one exact key for each of the input, store and output-reader channels. A length change misses immediately. Equal lengths require comparing the actual bits. For example, changing `1010` to `1001` preserves the number of grants but moves the second grant from clock 2 to 3 and changes the minimum period. Only the affected channel is replaced. An older gate holding that table can still use its snapshot.

A separate process starts at each idle interval of 0, 2 and 11 clocks. Original order follows the existing fixture generator. Grouped order is a stable sort by the three masks. Shuffled order uses Python's random generator with seed 312. These are synthetic locality controls. No time or storage is charged to reorder a live stream.

### Accounting

Keep the previous decision units. Add logical mask and table traffic before the decision window. For a mask of width W containing G grants:

* Scan has no setup. Population reads W bits once. Both walk a mask to locate grants and to test phase equivalence.
* Fresh builds rank and select with W mask reads, W rank writes and G select writes. Each bit comparison in the period search adds two reads.
* Reuse adds two reads per compared key position. A miss builds the same table as Fresh and adds W reads and W writes to copy its key. A hit skips construction. The three retained keys require up to 192 characters in addition to the tables.
* All three masks are prepared eagerly for a single-tile B1, even when no candidate is tried. A multi-tile B1 keeps the original launch guard and leaves the cache untouched.

Common validation, scalar metadata, allocation, initialization of unused storage, reference counting and arithmetic are excluded. A logical access has unit weight regardless of implementation. Setup is counted in the total and occurs outside the terminal search limit. The two imposed delays are sensitivity checks, with no conversion between work and clocks.

### Same finish times, different work

Each delay uses the same 25,200 pairs and an effectively unlimited search cap. No trial exhausted it. All variants matched the unmetered tile forecast for each pair, including publication times, transfer endpoints, signed products and reader outcomes. Aggregate savings remain 44,012 simulated clocks at zero delay and 26,974 at four clocks.

| Method | Search at delay 0 | Setup at either delay | Total at delay 0 | Total at delay 4 | Tables built |
|---|---:|---:|---:|---:|---:|
| Scan | 6,046,437 | 0 | 6,046,437 | 3,747,556 | 0 |
| Population | 2,603,129 | 666,540 | 3,269,669 | 2,281,833 | 0 |
| Fresh | 2,074,539 | 4,887,900 | 6,962,439 | 6,191,127 | 75,600 |
| Reuse, original | 2,074,539 | 2,775,900 | 4,850,439 | 4,079,127 | 10,920 |
| Reuse, grouped | 2,074,539 | 1,405,155 | 3,479,694 | 2,708,382 | 546 |
| Reuse, shuffled | 2,074,539 | 5,063,439 | 7,137,978 | 6,366,666 | 60,585 |

Grouping nearly eliminates rebuilds, yet comparing exact keys costs 1,316,898 reads. Population still wins in aggregate. A hardware tag comparison or different costs for writes and reads could change this result.

### When repeated use wins

This second experiment starts each fixture with an empty cache and repeats that identical pair N times. Let B be the three table construction costs, H the indexed decision work plus twice the sum of mask widths, and U the lowest per-run cost among Scan, Population and Fresh. A cold copy and a complete key match both cost two accesses per position. Reuse therefore costs B + NH. It strictly wins when N exceeds B/(U−H), provided U is greater than H. Otherwise it cannot win under these assumptions.

At zero delay, 2,052 fixtures win by their third execution, 3,208 by their eighth and 4,028 eventually. The other 21,172 never beat their cheapest uncached method. For the three-execution example, B = 48, H = 378 and U = 398. Two runs cost 804 versus 796. Three cost 1,182 versus 1,194. The winning threshold is fixture-specific and assumes unchanged masks, inputs and timing.

### Run locally

~~~sh
make grant-reuse-check
python3 -B tests/grant_reuse.py --write
~~~

The second command regenerates the embedded data after an intentional change. The `--reuse-pair` harness uses the work-pair format with methods 0 through 3 for Scan, Population, Fresh and Reuse. Before the trial log, a slash introduces comparison reads, key copy traffic, construction work and a rebuild bitmap (input 1, store 2, reader 4). The original `--work-pair` codes are unchanged.

Tests compare the sweep with the independent transfer calendar. They also run one example per threshold on both sides of the crossover, check invalid replacements and exercise equal-population changes, width changes, 64-bit masks and budget exhaustion. A mock DOM checks the offline controls. No hardware timing, power or area measurement is implied.

## First use

[Open the offline comparison](../lazy-grant.html) to vary the terminal limit for the same 25,200 synthetic pairs. How much preparation can the gate skip if it waits until a channel is queried?

The eager count and fresh index prepare all three masks before the decision. Each first-use method starts cold for every pair. A population count is needed only to find the nth grant. A rotation test alone scans the mask directly. The indexed method needs its table for either operation. All later trials in the same pair can use a completed result, even if the first trial was rejected.

Each setup probe spends one unit **before** the corresponding mask read or table write. The gate builds into a local variable. Only the final successful probe allows the completed count or table to become visible. On exhaustion, the gate keeps all charges, abandons the attempt and returns to the fixed schedule. The post-run audit scans the raw masks with accounting disabled. It cannot warm a channel for a later decision.

### Cost versus finish

Total work includes setup once. The decision limit applies per pair, across all candidate clocks. For eager methods it excludes advance setup. For first use it includes setup. This comparison assumes that eager preparation has enough lead time. The two policies have different advance work allowances.

| Delay | Method | Setup at full search | Full total | Total at 512 | Cutoffs at 512 | Clocks saved at 512 |
|---:|---|---:|---:|---:|---:|---:|
| 0 | Eager count | 666,540 | 3,269,669 | 2,738,640 | 1,869 | 30,497 |
| 0 | First-use count | 234,310 | 2,837,439 | 2,241,582 | 2,082 | 28,564 |
| 0 | Eager index | 4,887,900 | 6,962,439 | 6,655,560 | 1,178 | 36,277 |
| 0 | First-use index | 1,323,725 | 3,398,264 | 2,500,160 | 2,242 | 26,017 |
| 4 | Eager count | 666,540 | 2,281,833 | 2,040,133 | 1,108 | 19,299 |
| 4 | First-use count | 199,335 | 1,814,628 | 1,534,657 | 1,239 | 18,039 |
| 4 | Eager index | 4,887,900 | 6,191,127 | 6,050,798 | 722 | 22,325 |
| 4 | First-use index | 1,000,685 | 2,303,912 | 1,794,051 | 1,399 | 16,179 |

Without a binding limit all four methods match the unmetered calendar, saving 44,012 clocks at delay 0 and 26,974 at delay 4. At zero delay, 8,400 pairs never try an early slot. Just 5,300 pairs build the reader index and 5,125 need the reader count. That explains why waiting can help. With a limit of 512 and zero delay, the first-use count saves 2,547 more clocks than first-use indexing while spending 258,578 fewer units.

### Replay the last gain

Use pause 0, delay 0 and producer key (2, 2). B1 has shape (2, 1, 2), B2 and B3 both have shape (3, 2, 3), in M, K, N order. Input and store masks are both 11000. The reader has 40 zeros followed by two ones. The candidate at clock 239 costs 584 setup probes, 547 other probes and 216 event visits. At 1,346 units it misses the last event. Publication stays at 242 and the pair finishes at 570. At 1,347 the gate accepts 239 and finishes at 562. This one pair moves aggregate savings from 44,004 to 44,012. Some other pairs still exhaust the limit without affecting aggregate finish.

~~~sh
make lazy-grant-check
PYTHONPATH=tests python3 -B -m unittest test_lazy_grant.FirstUse.test_last_gain
python3 -B tests/lazy_grant.py --write
~~~

The last command regenerates the embedded histograms. The harness accepts the same mode 7 descriptor as the reuse experiment with `--lazy-pair`, method 1 for count or 2 for index. The four setup fields are zero comparisons, zero copies, construction probes including partial work, and a completion bitmap (input 1, store 2, reader 4). These probes already appear in the trial log. The existing work and reuse commands retain their original codes.

The explorer clips each full decision cost to the selected limit and assigns zero savings to every interrupted pair. Tests check every pair against direct C++ runs at 512 and an independent Python transfer calendar at full search. Additional tests interrupt every setup position on selected 64-bit inputs, exercise multiple rejected trials and check the launch guard on multi-tile B1. The workload and access weights are synthetic. Allocation, common validation and scalar bookkeeping remain excluded. The experiment supplies no hardware timing or area estimate.

## Staged grants

[Grant scheduling lab](../staged-grant.html) · [C++ table](../src/grant_stage.hpp) · [Test cases](../tests/test_staged_grant.py)

The first-use experiment gave eager methods unlimited advance preparation. Here every policy gets the same two limits per pair. The first covers counting grants before a decision. The second covers all remaining work across candidate publication clocks. Neither limit can borrow from the other.

### Resume the count and specialize the common query

Read mask bits in input, store, reader order. Remember how many positions have been seen, how many granted and the first granting phase. Stop at the advance limit. When a query needs a count, finish that channel from its saved position. A partial count never enters the arithmetic. A multi-tile B1 retains its original launch guard and spends no advance units.

Most transfers in the tile forecast ask for the **next** grant. For enabled channels wider than one phase, the first such query builds a distance table. Start with the first grant of the next rotation. Walk backwards, replacing the next grant whenever a set bit appears. At phase i, store the distance to that grant. The wrap is already included. For example, mask 10001 gives waits 0, 3, 2, 1, 0. Clock 7 starts at phase 2 and reaches clock 9.

For width W, construction costs W mask reads and W writes after counting. A lookup costs one read. Higher ordinals still skip complete rotations and scan a residual period. Rotation comparisons use raw bits. A table becomes visible only after the last write. A cutoff retains charges and returns to fixed service. The post-run audit never prepares a table.

The original implementation reserved three arrays of 64 unsigned bytes even when tables were disabled. This was 192 bytes of distance payload plus metadata and existing gate state. The [shared pool](#shared-table-storage) now provides the same staged behavior with a 192-byte ceiling. Logical traffic counts only accesses made by the policy. Initialization, allocation, arithmetic, scalar metadata and input validation are excluded. There is no claim about FPGA area, power, CPU speed or clock frequency.

### Equal limits on 25,200 synthetic pairs

Each pair has 16 advance units and 512 decision units. All three policies spend the same aggregate 349,200 advance units, included in total work. Savings are relative to fixed publication and use the later of the last product publication and reader completion.

| Delay | Eligible tables | Total work | Cutoffs | Faster pairs | Clocks saved |
|---:|---|---:|---:|---:|---:|
| 0 | None | 2,452,553 | 1,987 | 2,536 | 29,504 |
| 0 | Input and store | 2,243,524 | 1,124 | 3,170 | 36,779 |
| 0 | All three | 2,103,059 | 706 | 3,436 | 40,005 |
| 4 | None | 1,744,110 | 1,178 | 1,679 | 18,668 |
| 4 | Input and store | 1,612,164 | 646 | 2,054 | 22,958 |
| 4 | All three | 1,531,186 | 411 | 2,195 | 24,589 |

At zero delay, all three tables cut total work by 14.25% and increase saved clocks by 35.59% relative to counting alone. These percentages have different denominators. With full search the three policies reproduce the same 44,012 saved clocks at zero delay and 26,974 at four clocks. Advance preparation has a cost of its own. At zero delay and 512 decision units, going from no advance to 16 units with all tables adds 192,016 accesses and events for 424 additional clocks saved.

### Two opposite reader outcomes

Both examples use pause and delay zero. Keys follow the synthetic fixture order in [drain_sweep.py](../tests/drain_sweep.py). Shapes are M, K, N. The reader masks below use leading zeros.

| Producer key | B1, B2, B3 | Input, store, reader | Decision work at 16 advance units, none / two / three | Finish at 512, none / two / three |
|---|---|---|---|---|
| (2, 2) | (2,3,2), (2,2,3), (1,1,2) | 1, 10, 40 zeros then 11 | 551 / 495 / 381 | 419 / 378 / 378 |
| (3, 4) | (1,1,1), (3,2,3), (3,2,3) | 10, 10001, 22 zeros then 1 | 741 / 495 / 521 | 578 / 570 / 578 |

In the first case, the reader table saves another 114 decision units over the two-channel policy. Both already fit, so the finish stays at 378. In the second case, building the reader table adds 46 probes and saves only 20 in lookups. The resulting 521 units miss the limit by nine. Raise it to 521 to recover the eight clocks.

### Reproduce

~~~sh
make staged-grant-check
PYTHONPATH=tests python3 -B -m unittest test_staged_grant.Staged.test_reader_tradeoff
python3 -B tests/staged_grant.py --write
~~~

The last command regenerates the embedded histograms. The mode 7 harness accepts `--staged-pair` with decision limit, enabled channel count (0, 2 or 3) and advance limit following the shapes and masks. Its slash fields report advance reads, construction inside the decision, completed count bits and completed table bits. Bit weights are 1 for input, 2 for store and 4 for reader. Only the first field is added to the trial log for total cost.

The explorer stores full decision work with no advance, the width of the queried count prefix, and finish gain. The suite always needs either no counts, the first two, or all three. Subtract the smaller of advance allowance and queried prefix width from cold work. Clip to the decision limit, retaining the gain only when the decision fits. Separately add the advance reads across all masks, including unused prefixes. The test rejects a non-prefix query pattern.

Tests check direct C++ runs at 16 / 512 for every pair and compare full decisions with an independent Python transfer calendar. Both replay thresholds are checked on either side for all 65 advance settings. The standalone table test covers every nonzero mask through width 10, 64-phase single grants, wraparound and interrupted builds. A mock DOM exercises both budgets, the replays and the phase inspector.

## Shared table storage

[Open the allocation lab](../grant-pool.html) · [Scheduler](../src/tail_gate.hpp) · [Experiment](../tests/grant_pool.py) · [Tests](../tests/test_grant_pool.py)

Each channel has at most 64 phases. Reserving 64 wait values for every channel wastes space when masks are short. The C++ gate now owns one vector of unsigned bytes. It reserves one contiguous slice per selected mask, with disjoint offsets and one byte per phase. Width one needs no table. A table that does not fit is skipped and the next channel can still use the space. Only a completed table can answer a query. Counts and the fallback scan still work with zero bytes.

### What is known before the decision?

All policies get 16 advance reads and 512 terminal units per pair. They keep the staged counting and first-use rules. Input first tries input, store, reader. Store first tries store, input, reader. Reader first tries reader, store, input.

The descriptor rule starts with store first and omits three kinds of tables.

- A completed count equal to the width means every phase grants. A direct single-grant scan already takes one read.
- With two single-tile successors there are no single input transfers in the forecast. Each initial panel needs at least two bytes.
- A one-word B1 result usually gives the reader too few queries to justify construction. This is a heuristic. Multiple rejected candidates can change the payoff.

Allocation occurs once, after the advance pass. A partially counted mask gets no credit for unseen bits. A reservation can stay unused. The byte budget covers only distance payload. Vector capacity overhead, counters, offsets, control logic, validation and allocation costs are outside the model. A multi-tile B1 keeps the launch guard and reserves nothing.

### Measurements in the model

All results use zero imposed delay. Saved clocks compare the later of final publication and reader completion with fixed service. The first suite uses 8,400 matrix pairs at pauses 0, 2 and 11. The second uses seed 315, 1,200 new pairs at pause 3, and mask widths disjoint from the original suite. It includes scalar readers and dense or sparse masks. Totals are comparable within a suite.

| Pairs | Limit in bytes | Policy | Total work | Cutoffs | Saved clocks |
|---:|---:|---|---:|---:|---:|
| 25,200 | 0 | Any | 2,452,553 | 1,987 | 29,504 |
| 25,200 | 8 | Input first | 2,314,092 | 1,405 | 34,474 |
| 25,200 | 8 | Descriptor | 2,279,990 | 1,318 | 35,205 |
| 25,200 | 57 | Any fixed order | 2,103,059 | 706 | 40,005 |
| 25,200 | 57 | Descriptor | 2,092,769 | 680 | 40,165 |
| 25,200 | 57 | Hindsight | 2,084,522 | 679 | 40,173 |
| 1,200 | 57 | Store first | 157,514 | 130 | 889 |
| 1,200 | 57 | Descriptor | 157,239 | 129 | 897 |
| 1,200 | 71 | Descriptor | 157,611 | 133 | 913 |
| 1,200 | 192 | Descriptor | 158,090 | 134 | 881 |

In the original suite the widest combination is 10 + 5 + 42 = 57 phases. Increasing the limit beyond 57 cannot admit another table. The descriptor rule reserves 20.39 bytes per pair on average at 57. The gain over fixed ordering comes from skipping work. On the new masks, 71 is the smallest limit achieving the descriptor rule's highest aggregate savings. It is specific to this fixture set.

### When an extra byte hurts

With reader first on the original suite, raising the limit from 41 to 42 admits a long reader table ahead of competing transfers. Savings fall from 38,735 to 38,435 clocks. The change helps 61 pairs by 764 clocks combined and hurts 88 by 1,064.

The new suite exposes a failure of the descriptor rule itself. Use producer (2, 2), B1 shape (2, 2, 2), successors (1, 3, 1) and (2, 3, 3), input mask 100011, 17 store ones and 47 reader zeros followed by a one. The advance pass sees only ten store positions. A 16-byte limit admits the input table and the pair finishes at 431. A 17-byte limit admits the store first. The store always grants, so building its table is wasteful. Decision demand rises from 496 to 552. The gate stops at 512 and the pair finishes at 479. At 71 bytes the reader also fits and demand falls to 435. One other pair gains 16 clocks at the 16 to 17 transition, leaving a net loss of 32.

### Reproduction and checks

~~~sh
make grant-pool-check
PYTHONPATH=tests python3 -B -m unittest test_grant_pool.Pool.test_unseen_store
python3 -B tests/grant_pool.py --write
~~~

The last command regenerates the explorer. The mode 7 harness accepts `--pool-pair` with decision limit, policy, advance limit and payload limit (0 through 192). Policies 0 through 7 are explicit subsets with bits 1 for input, 2 for store and 4 for reader, tried in that order. Policies 8 through 11 select input first, store first, reader first and the descriptor rule. The staged report gains the reserved bitmap and reserved bytes after the completed bitmap.

For each pair the experiment runs all eight subsets to completion and checks their outputs against the unmetered forecast. The test also checks that forecast against an independent Python transfer calendar. At each capacity the explorer selects the corresponding subset and clips work to the deadline. A cutoff contributes zero gain. Allocation can change only when another subset fits. Direct capped runs at selected limits check the projection, storage bounds and transfer results. Hindsight minimizes demand among feasible subsets, breaking ties by smaller payload. It sees future trial costs and serves only as a bound. None of these results measure silicon area or elapsed hardware time.

## Late placement

[Open the grant replay](../late-grant.html) · [C++ gate](../src/tail_gate.hpp) · [Generator](../tests/late_grant.py) · [Regression tests](../tests/test_late_grant.py)

A store mask can look sparse or dense until the last bit arrives. The previous descriptor rule had to reserve space after 16 probes. The new policies defer the decision to the first single-grant request. Publication already counted both input and store masks to locate multiple bytes. The first reader query completes the third count. Only then can the gate inspect all three populations. A phase shortcut can avoid placement entirely.

**Late** tries store, input and reader in that order, with the same shape filters as the descriptor rule. It skips every fully open mask. Each placement check costs one terminal event, including a skip. At most three checks run per pair. Incomplete reservations and unfinished builds can consume space but cannot answer queries. Each build still charges one read and one write per phase. A successful lookup costs one probe.

**Late + math** also skips single-pulse tables. Once a channel's own count is complete, two cases allow a direct answer for the nth grant at or after clock t.

- Every phase grants. Return `t + n - 1`.
- One phase f grants in a period P. Return `t + (f + P - t % P) % P + (n - 1) * P`. Counting already recorded f. A request at f waits zero clocks.

These paths cost one probe per answer in the primary model, even at width one. They can accelerate the initial multi-byte queries before placement. Both policies keep the original scan for other unindexed requests. The limits cover distance bytes and abstract operations. Vector allocation, control area, modulo latency and physical clock frequency remain unmeasured.

### Where the choice matters

For the [17-byte example](#when-an-extra-byte-hurts), early placement needs 552 units. Late placement needs 499 including three control events, with six bytes for input. Arithmetic reduces demand to 278. At a 512-unit deadline both finish at 431 instead of 479. The first panel projects a slider change by comparing complete demand with the selected budget. Allocation snapshots always come from direct runs at 512.

The table below uses a 57-byte cap per pair, 16 advance probes, 512 terminal units and zero delay. Savings sum the reductions in finish clock relative to fixed publication. Work includes advance and capped terminal charges. Unbuilt bytes count the full width of reserved tables that never finished, summed across pairs. These totals do not represent peak memory.

| Synthetic suite | Policy | Saved clocks | Work | Cutoffs | Reserved bytes | Unbuilt bytes | Faster / slower vs early |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original, 25,200 | Early | 40,165 | 2,092,769 | 680 | 513,720 | 400,464 | — |
| Original | Late | 40,077 | 2,106,082 | 692 | 113,256 | 0 | 0 / 9 |
| Original | Late + math | 41,794 | 2,010,720 | 472 | 73,622 | 0 | 156 / 1 |
| Width sweep, 1,200 | Early | 897 | 157,239 | 129 | 39,588 | 33,100 | — |
| Width sweep | Late + math | 1,161 | 145,407 | 116 | 4,777 | 0 | 9 / 0 |
| Clustered mix, 1,200 | Early | 478 | 167,380 | 129 | 48,644 | 42,656 | — |
| Clustered mix | Late + math | 645 | 153,556 | 116 | 4,787 | 110 | 9 / 1 |

The new mix uses seed 316, pause 5, widths 9, 14, 19, 27, 34, 43, 55 and 62, and both contiguous and scattered grants. The original suite uses pauses 0, 2 and 11. The width sweep uses pause 3. Every capped run must produce the fixed trace on exhaustion or the unrestricted trace otherwise.

**Two counterexamples.** With producer (3, 4), pause 11, scalar B1, two (3, 2, 3) successors, both bus masks 11000 and reader 1, the early rule needs exactly 512 units. The placement checks raise this to 515 and finish slips from 610 to 618. The new mix also has a 512 to 515 case, moving from 370 to 386. Both recover at 515. These options remain experimental.

### Arithmetic cost sensitivity

At 57 bytes, increasing the assumed cost per direct answer reverses the comparison. Each extra unit is charged on every direct answer, even a trivial width-one case. The model assigns all arithmetic paths the same price.

| Units per answer | Original savings | Width sweep | Clustered mix |
| ---: | ---: | ---: | ---: |
| 1 | 41,794 | 1,161 | 645 |
| 2 | 37,162 | 889 | 422 |
| 3 | 34,012 | 857 | 342 |
| 4 | 29,860 | 745 | 216 |

For a completed decision, add the extra price times the observed answer count. A total above 512 gives zero savings. A previously exhausted run already has zero savings and cannot finish sooner under higher charges. This projection assumes the price changes only the cutoff. The model does not schedule a pipelined arithmetic unit.

~~~sh
make late-grant-check
python3 -B tests/late_grant.py --price
python3 -B tests/late_grant.py --write
~~~

The last command refreshes the offline data. The mode 7 harness takes `--late-pair` with decision limit, policy (0 late or 1 late with arithmetic), advance limit and byte cap. The pool report appends placement events, table reads and direct answers. Tests compare unrestricted results with an independent Python transfer calendar, exercise all 2,080 single-pulse width and phase combinations through width 64, and interrupt both policies at every budget through completion on the 71-byte replay.

## Separate grant costs

[Offline lab](../hybrid-grant.html) · [C++ controller](../src/tail_gate.hpp) · [Synthetic inputs and report](../tests/hybrid_grant.py) · [Checks](../tests/test_hybrid_grant.py)

The previous experiment doubled the price of every direct answer at once. That left an ambiguity. Is it the cost of finding a pulse phase, or simply the frequency of trivial requests, that moves decisions past the deadline?

### What changes

The controller charges three paths separately. A width-one mask always grants. A longer all-open mask also grants at every phase. A longer mask with exactly one grant per rotation needs the first phase and a modulo calculation. Mixed patterns retain the existing table and scan paths. The controller completes the count before using a formula. It charges each unit before publishing the answer, so a cutoff inside a multi-unit operation leaves the completed-answer counter unchanged.

All three layouts use the same store, input, reader priority and skip known arithmetic paths. The reference is the earlier descriptor rule (pool policy 11) without arithmetic.

- **Late** waits until the first single request, after all three counts are available. It pays one terminal event per channel.
- **Hybrid** assigns space in advance if every count is complete, otherwise it follows Late.
- **Locked** fixes the layout after the advance pass even when counts are incomplete. An unknown mask may occupy a slice. If counting later reveals a direct path, the reserved bytes stay unused. The layout never reads unseen phases to make its choice.

As in the reference, the model excludes advance placement logic from terminal work. This is a scheduling assumption. A design that needs extra descriptor cycles, expensive arithmetic or additional control storage can have a different ranking.

### Direct replays and projections

Each pair gets 16 advance probes, 512 terminal units and 57 bytes of distance payload. Delay is zero. The following entries are aggregate clocks saved against fixed publication. The first three policy columns use one unit for every direct answer. The last column changes only the single-pulse price to two.

| Synthetic suite | Pairs | Reference | Late | Hybrid | Locked | Locked with pulse at two |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original, pauses 0, 2 and 11 | 25,200 | 40,165 | 41,794 | 41,802 | 41,890 | 39,071 |
| Width sweep, pause 3 | 1,200 | 897 | 1,161 | 1,161 | 1,169 | 961 |
| Clustered, pause 5 | 1,200 | 478 | 645 | 645 | 672 | 632 |
| Mixed, pause 7 | 1,200 | 636 | 1,135 | 1,135 | 1,175 | 892 |

The mixed suite uses seed 317, widths 1, 3, 7, 11, 13, 21, 29, 37, 45, 53 and 61, with open, single-pulse and multi-grant patterns. The original suite has no longer all-open masks. Doubling only the width-one price lowers Locked savings to 39,800 there. Doubling only the longer open-mask price leaves that suite unchanged but cuts the clustered result from 672 to 502.

On the original suite at unit prices, Locked improves 165 pairs over the reference and slows none. This costs space. Summing reserved bytes over unrestricted decisions gives 463,635 for Locked, 112,500 for Hybrid and 73,622 for Late. The lab divides these totals by the pair count. This is neither peak allocation nor hardware area.

The C++ harness reports each path count for unrestricted decisions. For each price tuple, add the number of answers on each path times its extra price to unit demand. If demand exceeds 512, the decision falls back to the fixed trace and contributes zero savings. Charge at most 512 terminal units. This works because prices affect only the stopping point. The projection does not model parallel arithmetic or variable pipeline stalls.

### Cases worth replaying

1. With two 11000 buses and reader 1, the advance pass finishes all counts. Hybrid and Locked remove three placement checks, reducing demand from 515 to exactly 512 and moving finish from 618 to 610. Charging two units for each of the two width-one answers loses that advantage.
2. With widths 9, 55 and 55, only the input count is complete in advance. Hybrid still needs 515 units. Locked fits in 512 and finishes at 370 instead of 386. None of the three arithmetic paths runs here.
3. On the earlier 17-byte store example, Locked strands 17 bytes but still finishes at 431 with unit prices. Late and Hybrid reserve six bytes.
4. In the clustered suite, producer (3, 4), B1 (1, 5, 1), successors (4, 4, 1) and (3, 2, 1), and a 16-byte cap expose a loss. The input and store each need 14 bytes. Locked picks the store before learning it is always open. Late keeps the input table. Demand rises from 371 to 684 and the pair finishes at 634 instead of 610. This case keeps the new policies experimental.

### Reproduce

~~~sh
make hybrid-grant-check
python3 -B tests/hybrid_grant.py --write
~~~

The mode 7 harness accepts `--priced-pair` followed in the input descriptor by the terminal budget, policy (0 Late, 1 Hybrid, 2 Locked), advance budget, byte cap and three integer prices from 1 through 16 in width-one, open, pulse order. Three completed-answer counts follow the late report. The offline lab displays prices 1 through 4.

The sweep checks unrestricted schedules against a Python byte calendar, then compares the projected pulse-at-two decisions with direct capped C++ runs for all layouts and all 28,800 pairs. A smaller set exercises every displayed price tuple directly. Tests also interrupt a 16-unit pulse path, vary unseen bits and verify the four outcomes above.

## Pulse reduction

[Try the timing lab](../pulse-phase.html) · [Pulse unit](../src/pulse_phase.hpp) · [C++ tests](../tests/pulse_phase.cpp) · [Generator](../tests/pulse_phase.py) · [Schedule checks](../tests/test_pulse_phase.py)

The previous cost study assigned a flat price to a single-pulse answer. Here a C++ unit computes the answer without division or remainder on that path. A bus with period P grants only at phase F. Given a starting clock T, find the nth available grant, including T if it qualifies. Only a completed population count of one and a period of 2 through 64 select this path. Other service patterns keep their previous implementation.

### Two ways to find the first grant

For a power of two, the low bits of the unsigned difference give the exact wait, `(F - T) & (P - 1)`. This costs one unit and bypasses the timestamp register.

For any other period, start with a remainder of zero. Process all 32 bits of T from high to low. Shift the remainder left and insert the next bit. Subtract P once if the intermediate value reaches P. The old remainder is below P, so the intermediate value is at most 2P − 1 and one subtraction suffices. The result is the remainder of the prefix seen so far. After the final bit, subtract the remainder from F and add P once if negative.

The unit groups 1, 2, 4 or 8 successive bit operations per modeled step. Eight bits per step means four steps, with a longer dependent chain inside each step. The model includes the wait correction and final timestamp arithmetic in the answer path. It does not establish that this chain meets a clock target.

### A register for nearby requests

The optional register A holds the last returned grant on this channel. The earlier and normal forecasts can alternate, so the next request can move backward.

- If A − P < T ≤ A, the first grant is A.
- If A < T ≤ A + P, the first grant is A + P.
- Otherwise recompute from T. In particular, T = A − P is already a grant. Returning A would skip it.

Add (n − 1)P to the first grant in every case. Use a wide intermediate and reject a result beyond the signed 32-bit clock range. A successful request stores the final grant only if it changed. Count one unit per register lookup, including a miss, and one per write. A cutoff before the write leaves the previous timestamp intact. Each pair starts cold. Each of three immutable channels can use one 32-bit timestamp with −1 as the empty value, or 12 bytes total in addition to the table budget. The software also keeps diagnostic counters and checks the calendar identity. No synthesized resource count is implied.

### Results on paired schedules

The layout is Locked with 57 bytes for tables, 16 advance probes, 512 terminal units and zero delay. Width-one and fully open answers cost one unit. Both columns use the same mask shortcut. Savings compare each finish clock to fixed publication. Cutoffs count decisions that exhaust the terminal allowance.

| Suite at eight bits per step | Pairs | Recompute savings | Reuse savings | Recompute cutoffs | Reuse cutoffs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 25,200 | 39,493 | 40,205 | 766 | 666 |
| Width sweep | 1,200 | 913 | 1,057 | 126 | 121 |
| Clustered | 1,200 | 592 | 624 | 119 | 117 |
| Mixed | 1,200 | 724 | 796 | 124 | 120 |
| Pulse only | 1,200 | 536 | 840 | 104 | 81 |

The first four suites retain the [previous workloads](#separate-grant-costs). Seed 318 replaces all masks in the mixed suite with single pulses at powers of two and neighboring periods. It uses a four-clock pause. In unrestricted original runs both paths use 127,350 masks. Reuse replaces 50,321 of 65,202 full reductions with local answers and makes 59,616 writes. At eight bits per step 78 original pairs finish earlier with reuse and none finish later. Clustered traffic still spends 137,046 capped terminal units with reuse versus 136,579 without it. Work and finish time can move in opposite directions.

**An exact fit that fails.** At four bits per step use producer (2, 2), pause zero, scalar B1, both successors (3, 2, 3), input 1110000001, store 101 and reader 0000001. Recomputing costs 512 units and finishes at clock 442. Reuse costs 516 units and falls back to clock 458. The lab's loss preset selects this case. A wider step or more state is an architectural choice, with no measured frequency or hardware speedup here.

### Reproduction

~~~sh
make pulse-phase-check
python3 -B tests/pulse_phase.py --write
~~~

The second command refreshes the offline data. Mode 7 accepts `--phase-pair` with terminal budget, placement policy, advance allowance, distance bytes, bits per step and reuse (0 or 1). The priced report appends counts for mask answers, full reductions, local answers and timestamp writes. Counts cover completed answers. Trial work includes any probes spent on an interrupted answer.

The C++ unit test enumerates 3,644,088 queries across all supported phases and step widths, including backward jumps and high timestamps, then checks invalid inputs, overflow and interrupted writes. The Python sweep compares unrestricted C++ schedules to an independent transfer calendar. For each complete run the report replaces the unit pulse charge with the selected reduction, lookup and write costs. A higher cost can only move the cutoff. The test directly checks capped runs at eight bits per step across all 30,000 pairs and replays all 21 saved examples at their selected widths. The single-bus browser calculator accepts one-grant requests and starts cold on each run. These are software simulations. A clocked request interface and external RTL comparison remain open.

## Clocked pulse port

When the consumer stalls, the pulse unit may have a correct answer for a request that will be cancelled. Reusing this speculative result would change the next query's timing. [PulsePort](../src/pulse_port.hpp) keeps one committed grant per fixed calendar and updates it only when a successful response transfers. [Open the offline replay](../pulse-port.html) and use **Compare edge 15** to switch between the two outcomes.

### Interface and timing

The C++17 model represents one isolated port. A pulse occurs at every nonnegative timestamp congruent to the phase modulo the period. A request names a start timestamp and a one-based count. For example, with period 7 and phase 2, the second eligible grant starting at 30 is 37. Requested timestamps are independent of the clock driving the port.

Each call to `tick` returns signals sampled at that edge. Register changes appear one row later. A request transfers on input valid and request ready. A response transfers on output valid and response ready. Only an idle port accepts a request, so a response cannot be replaced on its transfer edge. Keep a waiting request stable until accepted or withdrawn on a flush. The model ignores unaccepted request data.

| Path | First valid response for acceptance at edge t |
|---|---|
| Power-of-two period or reuse hit | t + 2 |
| Stateless reduction | t + 1 + 32 / lanes |
| Reuse miss | t + 2 + 32 / lanes |

Periods range from 2 through 64. Phase is in [0, period). Lanes specify 1, 2, 4 or 8 bits processed per clock. The mask path always bypasses storage. Otherwise, a lookup checks whether the first eligible grant is the saved timestamp or its immediate successor. A miss costs one probe before reduction. Each reduction edge shifts in a group of bits from the most significant end. A reduced prefix is below the period, so appending a bit needs at most one subtraction per bit.

* Reset suppresses both transfers, abandons work and clears the anchor. It takes priority over cancel.
* Cancel suppresses both transfers and abandons work while retaining the previous anchor. Either control can interrupt a blocked response.
* During ordinary backpressure the offer, error and committed timestamp stay stable. A successful response commits on its transfer edge. Out-of-range results report overflow with data zero, and cannot change the anchor. A valid grant of zero has its error flag clear.
* Start must be nonnegative and count positive, both signed 32-bit. Invalid accepted requests or calendar settings throw. A 64-bit intermediate handles the largest count and period before checking the timestamp limit.

### Reproduce the counterexample

Run `make pulse-port-check` from the project root with a C++17 compiler, Python 3 and Node.js. To print the synthetic traces and comparison data, run `python3 -B tests/pulse_port.py` after the build. The test compares the embedded JSON with a fresh run.

For period 7, phase 2 and eight bits per clock, commit 9 and offer 37. Block the reply on edges 13 and 14. At edge 15, cancel with ready high or allow the transfer. Request the first pulse starting at 10 on edge 16. Both paths return 16. Cancellation retains 9 and the retry hits at edge 18. Acceptance stores 37 and the backward jump forces a reduction, delaying the reply to edge 22. A test of final values alone would miss an early write.

### Cost of a probe

The synthetic streams issue 64 first-grant requests starting at zero, with step 1 or 100 in timestamp space, on the same period-7 calendar. The source presents the next query as soon as possible. The sink is always ready. Counts include the first acceptance and final response transfer. Both modes must return identical sequences.

| Bits per clock | Stateless clocks, either step | Reuse clocks, step 1 | Reuse clocks, step 100 |
|---:|---:|---:|---:|
| 1 | 2176 | 224 | 2240 |
| 2 | 1152 | 208 | 1216 |
| 4 | 640 | 200 | 704 |
| 8 | 384 | 196 | 448 |

At eight bits per clock the nearby stream has one seven-clock miss followed by 63 three-clock hits. The distant stream misses every time, spending 64 extra clocks on lookups. Reuse requires a committed timestamp and validity state. The final multiply and add are assumed to fit in the last computation edge, and the anchor write shares the transfer edge. The earlier [operation budget](#pulse-reduction) prices a changed anchor separately. These isolated clock counts cannot be substituted directly into the accelerator schedule. Hardware frequency, area and RTL equivalence remain unverified.

### Independent checks

[Python](../tests/pulse_port.py) computes the answer by modulo arithmetic at acceptance, predicts a deadline and checks the reduced prefix with a direct remainder at each edge. The [C++ driver](../tests/pulse_port.cpp) checks every offer against a speculative copy of the existing functional implementation. [Regression cases](../tests/test_pulse_port.py) exercise all 2,079 period and phase pairs at eight settings, 312 flush traces, a 1,024-clock hold, signed limits, malformed input and 128 seeded random traces. The [viewer test](../tests/pulse_port.cjs) steps through all 90 displayed edges in a mock DOM.

To drive a case manually, pipe whitespace-separated integers to `build/pulse-port`. Each group begins with `period phase lanes reuse clocks` followed by one row per clock in the order `reset cancel request_valid start count response_ready`. The output columns are `stage anchor bits_left remainder request_ready response_valid overflow grant`. Stages 0 through 3 mean idle, lookup, reduction and offer. An empty anchor reads as −1. Each group starts cold.

## Clocked pair replay

Can a correct forecast arrive too late to change a launch? The [offline replay](../clocked-pair.html) uses three synthetic pairs from the matrix scheduler. Start with case C and response pattern `1000`. Select **One short** and then **Exact fit**. Raising the decision budget from 532 to 533 lets the accelerator finish at edge 394 instead of 436. The matrix result is identical.

### Two time domains

[TailGate](../src/tail_gate.hpp) now sends its single-pulse forecast queries through [ClockedGrants](../src/clocked_grants.hpp). The controller serializes requests and keeps independent state for read, write and result-reader calendars. Other operations keep their previous costs. Each pulse occupies one request edge, the calculation edges and one or more response edges. A changed timestamp commits on transfer, saving the separate write in the [abstract budget](#pulse-reduction). With the consumer always ready, demand equals the earlier estimate plus twice the number of pulse queries minus the number of charged anchor writes.

The repeating ready string is indexed by the total decision work since the first trial, including work between queries. It has 1 to 64 bits with at least one opportunity. Descriptor preparation has a separate allowance. A budget B pays for edges 0 through B − 1. A transfer on the last paid edge counts. An unfinished request is cancelled at the boundary before any further transfer. The cancellation consumes no additional decision budget and the gate stops trying to move the launch. In case A with `1000`, a request issued at 508 offers its result at 510. A budget of 512 cancels it just before the first ready edge at 512.

The matrix stream still follows its own clock. A successful forecast enables the earlier launch, while exhaustion retains the fixed launch grid. This experiment assumes a separate decision window. It does not establish that this window is available on a physical controller. Response stalls here affect the forecast engine. Operand and result traffic retain their own calendars.

### Controlled comparison

The [workload generator](../tests/drain_sweep.py) supplies 8,400 pairs at pauses 0, 2 and 11. Every row uses locked placement, 57 bytes of distance storage, 16 advance units, a 512-unit decision limit, eight bits per reduction edge and timestamp reuse. Savings sum the differences in final completion edges relative to the fixed grid. A cutoff can occur on a pair with no potential savings.

| Pulse accounting | Matrix clocks saved | Budget cutoffs | Paid work | Blocked reply edges | Cancelled in flight | Cancelled after a hold |
|---|---:|---:|---:|---:|---:|---:|
| Abstract | 40,205 | 666 | 1,738,391 | — | — | — |
| Always ready | 37,043 | 1,077 | 1,915,453 | 0 | 273 | 0 |
| Ready every second edge | 36,368 | 1,161 | 1,942,937 | 43,470 | 350 | 59 |
| Ready every fourth edge | 35,266 | 1,282 | 1,988,856 | 111,635 | 675 | 161 |

The handshake alone removes 3,162 clocks of projected savings. Waiting for every fourth response opportunity costs a further 1,777. These totals describe the chosen synthetic workload and budget. They do not predict clock frequency or measured hardware speed.

### Checks and trace fields

Run `make clocked-pair-check` with a C++17 compiler, Python 3 and Node.js. Run `python3 -B tests/clocked_pair.py --write` to regenerate the embedded dataset after building `build/slot-rom`. The viewer works offline.

* [Python replay](../tests/clocked_pair.py) takes the query inputs and intervening work gaps from an unrestricted run. It recomputes each grant by direct modulo, tracks committed anchors and finds the next ready edge. This checks timing independently of the C++ state transitions while sharing the original request sequence.
* [Tests](../tests/test_clocked_pair.py) compare the unrestricted schedule with the existing matrix reference and the bounded run with either that schedule or the fixed grid. The batch reader checks every output product. The three displayed workloads cover 4,716 budget settings across their nine traces. Additional checks exercise masks without pulse calls, malformed patterns, interrupted calculations and stalled offers.
* The [batch driver](../tests/commit_batch.cpp) accepts `--clocked-pair` with the same fields as `--phase-pair` followed by a response pattern after the reuse flag. The first twelve setup counters are unchanged. Each pulse then adds nine integers before the trial log. They give issue edge, channel (0 read, 1 write, 2 reader), requested start, count, previous grant, first visible offer, exclusive stop edge, returned timestamp and cancellation stage. Missing values use −1. A cancelled stage of 1 means lookup, 2 reduction and 3 offer. Only a transferred response contributes to the pulse answer count.

## Forecast window

Does the controller have time to finish? [Move the descriptor release edge](../forecast-window.html) to see how the answer changes. The earlier [separate decision budget](#clocked-pair-replay) permits up to 512 operations regardless of the time available before publication. This experiment puts controller work and matrix execution on one absolute clock. It uses event simulation with one charged operation per edge.

### When the inputs are available

1. A separate fixed-grid calibration runs one first stream for each of the three input calendar settings. The last accepted output byte is followed by the first commit offer, then an armed request one edge later. The saved hint H is therefore the last store edge plus two. The observed hints are 236, 308 and 226. Calibration uses a common scalar successor. The controller receives a prior timestamp as an input and has no access to the live stream's future store or completion log.
2. At release R, the successor's dimensions, periodic service calendars and pause are available. The successor must honor this descriptor. As in the paired tests, the driver checks it against the actual job. The controller reserves all 16 setup edges even if fewer mask positions are needed. The first decision edge is S = R + 16. Response readiness uses absolute edge S + j for decision step j.
3. One edge registers a successful result. For a ceiling C, the work allowance is `min(C, max(0, H - S - 1))`. A calculation using W operations becomes visible at S + W + 1. Equality with H is allowed. The controller conservatively requires the whole search to finish by H, even for a later candidate. A missing hint, empty window or failed search keeps the fixed grid.
4. [TailGate](../src/tail_gate.hpp) evaluates the proposal from the descriptor and hint as a timestamped event. A live request can take the planned edge only if it is armed, the proposal is ready and the same fixed opportunity is still pending. For example, if the observed arm is A and the plan targets T, the live guard requires `A <= T < fixed(A)`, where fixed(A) is the first edge at or after A congruent to 2 modulo 8. An early or late hint can still yield a valid target. A missed target is never replayed later. The original recovery rule restores the grid after an accepted advance.

The C++ simulation computes a prospective schedule before stepping the stream and gates its use by timestamp. This gives a timing model of an independent controller with no contention for datapath resources. Diagnostic work on discarded plans represents prospective demand. It does not measure power or actual activity after an early cancellation.

### What survives the deadline

These are sums of finish-edge differences relative to the untouched fixed grid on 25,200 synthetic pairs, with locked placement, 57 distance bytes, eight reduction bits per edge, timestamp reuse and a 512-operation ceiling. The same first-stream calendars repeat after calibration. The separate calibration cost is excluded. A pair can miss the budget even when its forecast would save zero clocks.

| Response | Release edge | Clocks saved | Faster pairs | Over budget |
|---|---:|---:|---:|---:|
| Always ready, separate budget | — | 37,043 | — | 1,077 |
| Always ready | 0 | 15,693 | 1,288 | 3,639 |
| Always ready | 64 | 10,080 | 867 | 4,187 |
| Always ready | 128 | 5,855 | 564 | 4,617 |
| Every fourth edge, separate budget | — | 35,266 | — | 1,282 |
| Every fourth edge | 0 | 15,015 | 1,228 | 3,715 |
| Every fourth edge | 64 | 9,470 | 831 | 4,243 |
| Every fourth edge | 128 | 5,487 | 536 | 4,654 |

In example A the always-ready calculation takes 274 edges. Release at 17 gives 17 + 16 + 274 + 1 = 308, exactly the hint. The live arm matches at 308, so publication moves from 314 to 311 and the pair finishes at 419 instead of 502. At release 18, the controller is one edge late. For example B, even release zero leaves only 219 operations against 318 required. The 64-clock potential gain disappears. These are simulated results under the stated deadline policy. The work prices and setup reservation have no external RTL or silicon validation.

### Reproduction

Run `make forecast-window-check` with C++17, Python 3 and Node.js. After building `build/slot-rom`, run `python3 -B tests/forecast_window.py --write` to regenerate the embedded data.

* [Window replay](../tests/forecast_window.py) uses the unrestricted query sequence and non-pulse work gaps. Python derives pulse grants and response edges by direct arithmetic. The C++ model runs all 25,200 pairs at release zero for both response modes during the sweep test. The slider groups later releases by response phase, then applies the available-work inequality to each group. The 321 positions represent timing projections. The first example also runs directly in C++ for every release under both patterns.
* [Tests](../tests/test_forecast_window.py) compare the full matrix calendar, result values and fallback schedule. The stale-hint sweep covers 48 inputs with offsets −10 through +10, including 48 exact matches. An independent replay computes the successor's transfers from the actual launch. The [viewer checks](../tests/forecast_window.cjs) cover both examples and both response modes in a mock DOM.
* The [batch driver](../tests/commit_batch.cpp) accepts `--window-pair` with the clocked pair format and two additional integers after the response pattern, hint and release. Use −1 for missing history. Both timestamps otherwise range from 0 to 1,000,000. Use delay zero and 0 to 192 setup edges. After the first twelve setup counters the driver writes hint, decision start, allowance, registered ready edge, proposed target, observed arm and a use flag, followed by the existing nine-field pulse records. Absent events read −1.

## Online arm history

A controller needs a forecast before the last store completes. Can it learn the arm edge from earlier streams without a calibration run? Open the [history replay](../arm-history.html), choose Aliased and compare three-slot LRU with Confirmed at pair 2. Then switch to Bursts and inspect pairs 5 and 6.

### What crosses the boundary

Each pair starts at local edge zero with fresh matrix state. Only the [history table](../src/arm_history.hpp) persists across pairs in one invocation. An external 8-bit tag identifies the first stream's scheduling context. Callers can reuse a tag across contexts. The controller gets the tag and successor descriptor before reading the live matrices. Its lookup uses no current completion data.

* The table starts empty. Scan newest to oldest, charging one edge per comparison, including the first invalid slot on a partial miss. A full miss scans every slot. With release R and P probes, the decision search starts at R + P + 16 under the [shared deadline](#forecast-window). The response phase also shifts. A missing or withheld hint keeps the fixed grid and costs zero decision steps. Lookup and the setup reservation still count.
* After the first stream finishes, record its actual first eligible edge, including on a miss, a failed search or an unused plan. Model one parallel table update edge overlapping the second stream. No next lookup occurs until the pair completes. FIFO refreshes an existing timestamp in place. LRU also promotes the entry. Both insert at the front and evict the last entry when full.
* Confirmed adds one bit per LRU entry. Permit a hint only when the two latest observations for that resident tag agree. Clear the bit on insertion or disagreement. All policies keep the existing live guard. A proposal must be ready and fall between the actual arm edge inclusive and its first fixed slot exclusive.
* Each entry needs a valid bit, eight tag bits and a 20-bit local timestamp up to 1,000,000. Two and three slots imply 58 and 87 logical bits, or 90 for three confirmed entries. These counts assume physical ordering and exclude comparison logic, update wiring and the separate 57-byte grant pool. The C++ object layout differs. Parallel movement and the one-edge update are modeling assumptions.

### Same pairs, different histories

Each row uses all 8,400 [synthetic pairs](../tests/drain_sweep.py) once, including the first observation. The pause is two edges, release is zero, the ceiling is 512 operations and the reply pattern is `1000` with eight lanes and anchor reuse. A, B and C label the first stream's (gap, phase) settings (2,2), (3,4) and (2,0). Their observed arm edges are 236, 308 and 226. The other inputs vary over 2,800 successor descriptors. Cyclic repeats ABC, Grouped uses three runs of 2,800 and Mixed repeats ABACBC. Aliased repeats ABC with one tag. Bursts repeats AAAABBBBCCCC with one tag.

| Sequence | 2 FIFO | 2 LRU | 3 LRU | 3 confirmed LRU |
|---|---:|---:|---:|---:|
| Cyclic | 0 | 0 | 4,308 | 4,308 |
| Grouped | 4,389 | 4,389 | 4,389 | 4,389 |
| Mixed | 1,787 | 575 | 4,308 | 4,308 |
| Aliased | 0 | 0 | 0 | 0 |
| Bursts | 2,853 | 2,853 | 2,853 | 1,975 |

Numbers are sums of simulated clocks saved against fixed publication, using the later of final publication and reader release for each pair. The experiment excludes any cost of reordering independent jobs. It makes no claim about wall time, power, synthesis or measured hardware speed.

* **Capacity and recency.** Two slots miss on all 8,400 cyclic accesses. In Mixed, the third access promotes A only under LRU. On the fourth access FIFO drops A while LRU drops B, which is needed next. The two-slot policies miss 4,200 and 5,600 times respectively.
* **False confidence.** In Aliased, three-slot LRU makes 8,400 probes and 8,400 updates. All 8,399 hits supply stale hints. On pair 2 the previous arm of 236 proposes 240, before the actual 308. The guard rejects it and both schedules finish at 410. Confirmation withholds every hit and eliminates all 415,318 prospective decision steps. It still pays for lookup and training.
* **A counterexample.** In Bursts, both three-slot policies issue 2,099 incorrect hints at transitions. Confirmation suppresses the next correct hint in each run. Total decision steps fall from 415,318 to 310,210, yet both spend 88,939 on unused stale plans. Confirmation loses 878 saved clocks. Work counts prospective controller steps, including computation that a physical cancellation might avoid.

### Reproduce the replay

Run `make arm-history-check` with C++17, Python 3 and Node.js. After building, `python3 -B tests/arm_history.py` prints the totals. Add `--json` for the embedded records. The [viewer](../arm-history.html) samples the first twelve pairs, two group boundaries and a largest gain from each configuration. [Node tests](../tests/arm_history.cjs) exercise the controls in a mock DOM.

The [Python audit](../tests/arm_history.py) maintains an oldest-first ordered dictionary, deriving updates from a separate fixed-grid run. The [tests](../tests/test_arm_history.py) check all 20 runs against an independent byte calendar including reader conflicts and matrix values. They also replay 240 seeded pairs across three timing conditions, four capacities and three policies against explicit windows, including every pulse trace and work log. Prefix, eviction, invalid input and timestamp boundaries have direct tests.

Use `build/slot-rom --history-pair` with the window format. After the pair count supply capacity (1 through 4) and policy (0 FIFO, 1 LRU, 2 confirmed LRU). Replace each hint with the 0 through 255 tag. Release must be nonnegative and release plus probes cannot exceed 1,000,000. The timing report adds probe count and victim tag (−1 for none) after the use flag. A withheld hint is −1. All other fields retain their window meanings.

## Bounded search

[Open the replay](../bounded-search.html) and compare three decisions. How many early publication slots should the controller consider? In what order? Can it finish checking a slot sooner by predicting the last input grant directly?

### Model

Each run starts with the same empty three-entry LRU [history](#online-arm-history), a separate tag per context and the cyclic ABC sequence. Pause is two edges, descriptor release is zero and response readiness is `1000`. Setup reserves 16 edges after serial lookup. The remaining search uses the existing 512-step ceiling, 57-byte pool, eight lanes and anchor reuse. These are sums over separately timed pairs. Only history persists.

* **Limit.** Inspect up to five legal slots or stop after one. The count excludes opportunities already forbidden by recovery and successor spacing. A rejection spends work. A cutoff ends the entire search. A completed, safe prediction still needs the live eligibility check.
* **Order.** Test earliest or latest first, stopping on the first safe slot. A slot that changes no successor traffic can be very cheap to check and save zero finish clocks.
* **Individual or grouped reads.** At the start of a multi-tile suffix product, the mesh must load F = K × (first tile height + first tile width) bytes before computing. No writes can conflict with those input transfers. The reader can run concurrently. During this interval, repeatedly asking for the next read grant F times reaches the same edge as asking once for grant F. Grouping charges that query and one visit. It leaves later prefetch, arbitration and the actual matrix transfers unchanged. The post-run C++ audit visits every byte even when prediction uses grouping.
* **Adaptive rule.** For fully open and single-pulse masks use the direct grouped path. For a mixed mask of period P, an F-th grant lookup can scan up to P positions after skipping whole rotations. Group when P + 1 ≤ 2F. Individual lookups cost at least one probe and one visit per byte. This local rule ignores changes to downstream table construction, pulse anchors and the reply phase. The model assumes the comparison and candidate selection fit existing control logic, with no extra modeled cycle. There is no hardware timing proof.

### Evidence

The [generator](../tests/bounded_search.py) runs the eight combinations of count, order and individual/grouped reads, then evaluates adaptive reads at both counts in earliest order. Original contains 8,400 pairs. Shifted crosses four new opening shapes, five suffix pairs, five read masks, four write masks, three reader masks and three contexts. The Shifted results informed the adaptive rule. Held out uses 400 further descriptors with new read periods and seed 323, repeated across the same three contexts. It tests generalization to new successor traffic only.

| Policy | Original saved | Shifted saved | Held out saved | Decision steps | Faster / slower pairs vs baseline |
|---|---:|---:|---:|---:|---:|
| Five, earliest, individual (baseline) | 4,308 | 1,922 | 184 | 774,216 | 0 / 0 |
| One, earliest, individual | 4,308 | 1,922 | 184 | 772,891 | 0 / 0 |
| Five, latest, individual | 1,686 | 310 | 48 | 362,352 | 0 / 388 |
| Five, earliest, grouped | 4,920 | 2,423 | 200 | 765,838 | 109 / 1 |
| Five, earliest, adaptive | 4,920 | 2,431 | 200 | 765,886 | 109 / 0 |
| One, earliest, adaptive | 4,920 | 2,431 | 200 | 764,421 | 109 / 0 |

Savings are simulated clocks against the fixed grid. Finish is the later of final publication and reader release. Counting edge zero, fixed execution totals 6,110,654 clocks. Baseline takes 6,104,240 and the last row takes 6,103,103. The additional 1,137 clocks represent **0.0186%** of baseline time. Only two held-out pairs improve, each by eight clocks. The work column counts prospective decision steps, independent of matrix execution. Fewer steps do not translate directly to lower elapsed time.

### Three counterexamples

1. **Grouping can cost more.** Shifted pair 2,872 uses read mask `10110001`, write mask `01011` and a continuously ready reader. The first multi-tile suffix needs four initial bytes. Individual forecasting spends 148 probes and 68 events. It registers at edge 19 + 216 + 1 = 236, exactly the deadline. Grouping uses 155 probes and 61 events before running out of time. Publication falls back from 238 to 242 and finish slips from 386 to 394. The mixed-mask test compares 9 with 8 and keeps individual reads here.
2. **A cheap decision can miss the gain.** Original pair 5,603 takes 26 steps in latest-first mode and selects 313. Earliest-first spends 284 steps to select 311. The difference in completion is 502 versus 419 because the two launches interact differently with periodic service.
3. **An equal finish can hide a later launch.** With adaptive reads, one trial delays the first stream's publication in ten original pairs compared with five trials. On pair 1,388 publication moves from 313 to 314 and both finish at 370. A system that also values first-stream latency may prefer a longer search.

### Reproduce

Run `make bounded-search-check` with C++17, Python 3 and Node.js. After building, `python3 -B tests/bounded_search.py` prints the totals. Append `--json` to regenerate the embedded replay records. The viewer includes the first and largest finish changes in each direction for each policy when present, plus the first publication delay under the one-trial adaptive policy.

The [tests](../tests/test_bounded_search.py) replay every completed trial against an independent Python calendar, check legal order using a recovery search, compare actual launches and reader conflicts, and verify exhaustion and cutoff behavior. The batch parser checks signed results. Extra tests cover stale hints, malformed descriptors and a reduced four-pair reproducer. [Node checks](../tests/bounded_search.cjs) exercise the controls in a mock DOM.

The [driver](../tests/commit_batch.cpp) accepts `--search-pair` with the history format. Between the history header and the first pair, insert three integers. The trial limit is 1 through 5, the order flag is 0 for earliest or 1 for latest and fill mode is 0 for individual, 1 for grouped or 2 for adaptive. The old history mode retains `5 0 0`. Trace fields are unchanged. No external RTL, measured throughput or power result is implied.

## Retry pruning

A short search looked sufficient on the earlier grids. Can a rejected candidate hide a useful later one? [Move the descriptor arrival](../bounded-search.html#retry) to see two cases where the second trial matters. All three policies here use adaptive fill forecasts and search earliest first. A trial considers publishing the last result of stream A early so that stream B can start sooner.

### Two deadline crossings

| Screen ID | Arm | Rejected target | Next target | One trial finish | Full and pruned finish | Last arrival with a gain |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 785345 | 532 | 535 | 536 | 674 | 658 | 147 |
| 956042 | 723 | 727 | 728 | 946 | 930 | 432 |

For 785345 the first decision consumes 200 probes and 41 events. The second takes 87 probes and 39 events. At arrival 147, the history probe, 16 setup clocks, 367 decision steps and one register edge put the answer at 532, exactly on time. At 148 the controller falls back to the fixed slot at 538. In the viewer, the slider changes the finish comparison. The table retains the original search record for reference.

### Why stop after some rejections?

Use the first **publication of B** as the boundary. The opening product fits one tile. Delaying A cannot advance the last input grant for that tile. The compute wave has constant length, so the last store and the next publication slot are also nondecreasing. Publication slots lie eight clocks apart. Suppose a completed trial fails the downstream publication or reader-release check and its first B publication is exactly eight clocks earlier than on the fixed path.

Every later candidate up to the fixed slot must now produce one of two first B publication times. The reader starts at that publication and the remaining shapes and absolute calendars are identical. The earlier time repeats the rejected suffix. The later time gives the fixed suffix. Neither can improve the legal pair finish. A budget cutoff supplies no such evidence. The rule requires forward order, a single-tile opening product and full suffix forecasting. Larger gains leave intermediate slots open, so the search continues. The live gate still checks the predicted target against actual eligibility and the fixed slot.

This trades away some early A publications. In case 1, the full search rejects 535 and 536 and accepts 537. Pruning stops after 535, reducing work from 459 to 239 steps. A publishes at 538 and the pair still finishes at 714. Keep the full search when an earlier A result has value independently of B.

### Evidence and limits

The [C++ screen](../tests/retry_probe.cpp) draws one million synthetic descriptors with MT19937 seed 324 and zero-based IDs. It uses ten arm times, pauses from 0 to 23, descriptor arrivals from 0 to 3, a single history probe, a 512-step ceiling, 16 setup clocks, 57 bytes, eight lanes, anchor reuse and response mask `1000`. This is a gate search. Of 900,700 plans found with individual input grants, adaptive forecasting changed no target and made none ready later in this sample.

Pruning shortened 2,782 searches and reduced total prospective work from 129,355,564 to 129,033,433 probes plus events. The model compares the existing publication difference to eight within the same step. These counts do not measure circuit area, clock frequency or elapsed matrix clocks.

The [matrix replay](../tests/retry.py) runs every case in which the full adaptive search accepted a retry. Each scored pair follows an identical warm-up pair in a one-entry history. Of 1,134 retries, pruning kept 39 and skipped 1,095. All pruned finishes matched the full search. Only the two cases above finished earlier than with one trial. This selected sample does not estimate real workload frequency.

Run `make retry-check` with C++17, Python 3 and Node.js. Then `python3 -B tests/retry.py --json` regenerates the embedded data. The batch driver accepts `--pruned-pair` with the same input as `--search-pair` and search header `5 0 2` for this comparison. The existing modes keep their previous behavior.

[Independent byte-calendar tests](../tests/test_retry.py) check the fixed schedule, completed trials, remaining edges after the stopping condition, actual launches, reader release and signed results. The three viewer cases cover all 1,790 arrivals from zero through the respective arm edges. Separate tests exercise stale hints and unsupported configurations. [Node tests](../tests/retry.cjs) exercise both panels in a mock DOM. These results cover software simulation only.
