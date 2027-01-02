# ArrayScope

**Can two schedules have the same cache miss count and different runtimes?** This cycle-by-cycle C++17 simulator follows signed 8-bit operands across a systolic array. A Python planner searches for the cheapest order in which to compute the output tiles. An offline inspector lets you pause a multiply, follow an accumulator and see which panels stayed in the cache.

[Download project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) · [Engineering portfolio](https://github.com/leopark0623-png/engineering-portfolio) · [Model and trace format](docs/MODEL.md) · [Roadmap](docs/ROADMAP.md)

## Start here

After extracting the ZIP, open the HTML files locally. Each demo works offline.

| Goal | Start with | Try this |
|---|---|---|
| Follow one multiply | [Array inspector](index.html) | Select a cell, inject stalls and step through a held sum. |
| See why one clock matters | [First divergence](divergence.html) | Find the first incorrect partial sum. |
| Compare schedules | [Pause planner](phase-gaps.html#finite) | Switch from even spacing to minimax. |
| Check when the last reader finishes | [Move the reader phase](byte-replay.html#handoff) · [Reproduce the comparison](docs/BYTE_REPLAY.md#handoff-and-reader-release) | At the same rate of one opportunity per 30 clocks, moving phase 8 to 9 changes pair completion from 608 to 554. The producer trace is identical. Run `make reader-tail-check`. |
| Find a transfer error hidden by equal finish times | [Compare offers](byte-replay.html#compare) · [CSV format and checks](docs/BYTE_REPLAY.md#controller-replay) | All three runs finish at clock 674. Delayed service first differs at 547. An operand bit change appears at 542, five clocks before acceptance. Run `make pair-trace-check` or paste a local CSV into the demo. |
| When is a second trial worth it? | [Move the arrival edge](bounded-search.html#retry) · [Pruning argument and replay](docs/TAIL.md#retry-pruning) | One trial loses 16 clocks in each of two synthetic cases. Pruning preserves both gains and matches the full search on 1,134 replayed retries. It can delay the first stream. Run `make retry-check`. |
| Can fewer predictions improve completion time? | [Search budget replay](bounded-search.html) · [Method and counterexample](docs/TAIL.md#bounded-search) | On 13,200 pairs, limiting the search to one early candidate alone saves no extra clocks. Changing how the controller predicts input fills saves another 1,137 clocks (0.019% of baseline time). See why grouping every fill loses eight clocks on shifted pair 2,872. Run `make bounded-search-check`. |
| When is a timing prediction worth using? | [Online history](arm-history.html) · [Cold-start experiments](docs/TAIL.md#online-arm-history) | A shared tag gives 8,399 hits and zero correct predictions. Requiring two matching observations eliminates 415,318 wasted search steps in that sequence but loses 878 saved clocks in four-pair bursts. Run `make arm-history-check`. |
| Does the forecast finish before the matrix needs it? | [Shared timeline](forecast-window.html) · [Timing assumptions and tests](docs/TAIL.md#forecast-window) | A separate budget projects 37,043 saved clocks. Only 15,693 survive the shared deadline. Move descriptor release from edge 17 to 18 and watch one 83-clock gain disappear. Run `make forecast-window-check`. |
| Can a slower reply change a matrix launch? | [Decision deadline replay](clocked-pair.html) · [Method and test cases](docs/TAIL.md#clocked-pair-replay) | Compare three response patterns on 25,200 simulated pairs. Move the budget from 532 to 533 to recover 42 clocks on one example. Run `make clocked-pair-check`. |
| What happens if a stalled grant is cancelled? | [Pulse port replay](pulse-port.html) · [Clock contract and tests](docs/TAIL.md#clocked-pulse-port) | Toggle edge 15 between acceptance and cancellation. The same retry returns 16 at edge 22 or 18. Run `make pulse-port-check` to verify every row. |
| Can a controller reuse the last grant? | [Pulse timing lab](pulse-phase.html) · [Algorithm and checks](docs/TAIL.md#pulse-reduction) | Step through backward requests and long jumps. Compare two division-free pulse paths, then replay a 16-clock loss from storing state. |
| Which grant operation changes the decision? | [Grant cost lab](hybrid-grant.html) · [Model and tests](docs/TAIL.md#separate-grant-costs) | Double only the single-pulse cost, then switch workloads. Replay two exact fits and a 24-clock loss from locking a table too early. |
| Can a cheaper grant calculation miss a deadline? | [Grant replay](late-grant.html) · [Results and tests](docs/TAIL.md#late-placement) | Recover 48 simulated clocks on a 17-byte example. Then double the cost of arithmetic and see the aggregate advantage disappear. |
| Can more table space hurt? | [Allocation lab](grant-pool.html) · [Replay and limits](docs/TAIL.md#shared-table-storage) | Increase the limit from 16 to 17 bytes on the new masks. See how a store table displaces a useful input table and costs one pair 48 clocks. |
| When does indexing help? | [Grant scheduling lab](staged-grant.html) · [Design and tests](docs/TAIL.md#staged-grants) | Keep both budgets equal across policies. Replay a 41-clock saving and an 8-clock loss, then inspect the wait at each bus phase. |
| Should the gate wait until first use? | [First-use explorer](lazy-grant.html) · [Replay and checks](docs/TAIL.md#first-use) | Compare setup and clock savings under a 512-unit limit. Toggle 1,346 and 1,347 to see a single missing event cost eight simulated clocks. |
| Does a grant index pay for itself? | [Reuse explorer](grant-reuse.html) · [Setup costs](docs/TAIL.md#grant-reuse) | Include construction and exact key checks. Counting grants once per mask has the lowest aggregate cost here. Try grouping and shuffling the same 25,200 pairs, then find a case where reuse wins on the third execution. |
| How much search can we afford? | [Decision budget](decision-work.html) · [Method and controls](docs/TAIL.md#decision-work) | Set a limit of 512 probes and event visits per pair. Indexing the grant masks keeps 36,277 of 44,012 possible clock savings on this sweep, versus 11,242 with scanning. Try the last useful step from 766 to 767. |
| Can two reads beat a write? | [Tile replay](tile-forecast.html) · [Port model and checks](docs/TAIL.md#tile-forecast) | Step from clock 418 to 419. A write wins both ports, then both reads transfer together. Predicting this interaction across tiles raises net savings from 12,408 to 44,012 simulated clocks on the same 25,200 pairs. |
| How much early work can we keep? | [Lookahead dashboard](lookahead.html) · [Experiment](docs/TAIL.md#finite-lookahead) | Switch between an 83-clock gain and a 41-clock loss. Following output contention through two later products raises aggregate savings from 1,440 to 12,408 simulated clocks across 25,200 pairs. |
| Can a faster producer leave a reader waiting? | [Reader phase controls](batch-recovery.html#drain) · [Tradeoffs](docs/TAIL.md#when-the-reader-finishes-last) | Select clock 344. A store delays the reader by 23 clocks even as the producer saves eight. Compare 528 simulated reader schedules. |
| Can earlier reads delay a matrix? | [Matrix launch](batch-recovery.html#shape) · [Bound and checks](docs/TAIL.md#matrix-launch-under-stalls) | Follow a five-clock head start that costs sixteen clocks. Preserving the first multi-tile read cuts slower pairs from 39 to 0 in 14,400 simulations, with fewer total clocks saved. |
| Can saving four clocks cost sixteen? | [Two batches on one clock](batch-recovery.html) · [Contract and sweep](docs/TAIL.md#two-batches-on-one-clock) | Replay six matrix products. Across 10,584 simulated pairs, the spacing guard removes 111 slowdowns while giving up 2,376 clocks of aggregate savings. |
| Can an earlier result slow the next client? | [Move the last publication](tail.html) · [Slot budget and checks](docs/TAIL.md) | Replay a phase shift that took 626 clocks. The terminal gate finishes at 608 versus 610 on the fixed grid, but a request at 618 waits eight extra clocks. |
| How much time does a schedule lookup cost? | [Replay lookup traffic](slot-rom.html) · [Timing and limits](docs/STORE_BOUND.md#schedule-lookup-latency) | Switch from **Miss the first read** to **Use free slots**. A six-byte fetch costs 128 clocks in one case. A separate [phase-change test](docs/STORE_BOUND.md#when-the-phase-changes-during-a-batch) exposes the remaining risk. |
| Can one clock of delay become 129? | [Input phase replay](phase-guard.html) · [Bound and storage costs](docs/STORE_BOUND.md#preserving-first-reads) | Try **Two missed slots**, then **Keep the reads**. Across 2,240 profiled inputs, a 1,029-byte table avoids every slowdown and saves about 0.10% in aggregate before lookup costs. |
| Does a faster schedule transfer to new jobs? | [Compare 165 cases](commit-sweep.html) · [Search and verification](docs/STORE_BOUND.md#workload-sweep) | Only one of 35,960 masks avoids every fitting delay. Open Read +1 at gap 1 to see how missing one input slot moves the last result from 130 to 139. |
| Can the same slot budget finish a batch earlier? | [Compare publication schedules](store-bound.html#design) · [Design and checks](docs/STORE_BOUND.md#from-a-byte-to-a-batch) | At gap 3, change the period from 8 to 32. One run finishes at 323 instead of 330. Check the cost on 66 runs with `make commit-schedule-check`. |
| How long can a store wait? | [Two-arbiter replay](store-bound.html) · [Bound and evidence](docs/STORE_BOUND.md) | At gap 32, move the reader request one clock later. The byte arrives 64 clocks earlier and the batch still ends at 3298. [Forecast the grant](docs/STORE_BOUND.md#forecast-at-first-offer). Run `make store-bound-check`. |
| Can a faster read delay the whole job? | [Output port replay](output-port.html) · [Arbitration and fault injection](docs/OUTPUT_PORT.md) | Inspect clocks 59 and 76. Run `make output-port-check`. |
| Is a third output bank worth 12 bytes? | [Compare 189 pairs](producer-banks.html) · [Timing and storage](docs/PRODUCER_BANKS.md) | Try Longest delay and Hidden wait. Run `make producer-banks-check`. |
| Can a single read mix two jobs? | [Bank swap replay](bank-reader.html) · [Width and stalls](docs/BANK_READER.md) | Compare clocks 65–67, then stall the first four-word offer. Run `make bank-reader-check`. |
| Can a reader see a partial update? | [Atomic publication](retained.html) · [Experiment](docs/RETAINED_PINS.md) | Step from clock 39 to 40. A one-clock read error leaves the generation and final result intact. Run `make retained-pins-check`. |
| Can a correct result hide a reset bug? | [Receiver replay](observed.html) · [Clock-by-clock check](docs/OBSERVED.md) | Compare resets 98 and 105. A single stale bit can publish a replacement eight clocks early. Run `make observed-check`. |
| When is a completed matrix visible? | [Commit replay](commit-risk.html) · [Deadline analysis](docs/COMMIT_RISK.md) | Watch 56 bytes wait behind a final handshake. Reproduce a missed deadline and a reset on the acceptance edge with `make commit-risk-check`. |
| What if the start clock is unknown? | [Launch grid](phase-risk.html) · [Minimax search](docs/PHASE_RISK.md) | Compare 91 clocks at one phase with 101 in the worst case. Find the 96-clock guarantee in 39 runs across 144 choices. Run `make phase-risk-check`. |
| When must each request win? | [Wait explorer](wait-bounds.html) · [Phase bounds](docs/WAIT_BOUNDS.md) | Shift one schedule to halve worst waits from 16 to 8 clocks. See why jobs with equal bounds finish seven clocks apart. Run `make wait-check`. |
| Can a request lose twice? | [Bus replay](fair-bus.html) · [One-bit arbitration](docs/FAIR_BUS.md) | Bound consecutive losses on either channel. Compare 117 → 105 clocks with a 113 → 115 counterexample. Run `make fair-check`. |
| Can a blocked input predict contention? | [Three-policy replay](guarded.html) · [Guard design and tradeoffs](docs/GUARDED.md) | Follow one request through three denials. On four tiles, eager finishes in 102 clocks, baseline in 115 and guarded in 117. Run `make guarded-check`. |
| Can an earlier write slow the next tile? | [Grant replay](pack-ahead.html) · [Lookahead and reset](docs/PACK_AHEAD.md) | At clock 55 an early write delays the last input until 62. Switch to independent channels to isolate the cause. Run `make pack-ahead-check`. |
| When does a one-clock read cost seven clocks? | [Timing inspector](bank-timing.html) · [Registered bank responses](docs/BANK_TIMING.md) | Step through a missed ready window and compare serial and pipelined reads. Run `make bank-timing-check`. |
| How can two single-read banks match two ports? | [Bank replay](output-banks.html) · [Placement and checks](docs/OUTPUT_BANKS.md) | Change the live tile width to reverse the winning layout. Stripe matches all 762 reference timelines. Run `make output-banks-check`. |
| Compare two output read ports | [Ready pattern replay](port-replay.html) · [Read schedule](docs/TWO_PORTS.md) | Keep a split word and inspect clocks 12–13. Four fewer reads save time for 26 of 127 patterns. Run `make pack-ports-check`. |
| Trace a byte back to its accumulator | [Packing inspector](packing.html) · [Width comparison](docs/PACKING.md) · [Chart](examples/packing.svg) | Switch from 7 to 8 bytes. At write phase 4, cycles fall from 63 to 48 and peak source demand falls from three words to two. Run `make packing-check`. |
| Follow an offer cancelled before acceptance | [Producer replay](byte-replay.html#producer) · [Experiment](docs/OFFER_SOURCES.md) | Compare clocks 96 and 97 after reset 49. Run `make offer-check` to see why 542 stale selections changed only 16 final matrices. |
| Detect stale writes even when bytes match | [Byte replay](byte-replay.html) · [Source tracking](docs/BYTE_REPLAY.md) | Select reset 56. Compare the first stale source at 106 with the first wrong value at 112. Run `make byte-replay-check`. |
| Trace a cancelled half-word | [Two memory channels](docs/PIN_BUS.md) | Run `make pin-bus-check` to see why 38 accepted bytes produce a 36-byte matrix. |
| Debug a reset during backpressure | [Correct output, stale inputs](stream-pins.html) | Compare clocks 41 and 42, then jump to the first mismatch and recovery. |
| Compare tile boundaries | [Fewer flips, larger bursts?](tile-carry.html) | Step back from clock 5, then force a reset before tile 2. |
| Inspect multiplier inputs | [Does zero switch less?](operand-isolation.html) | Step from clock 0 to 1 and compare the constant right operand. |
| Compare registered responses | [The last slot](registered-timer.html) | Choose Reuse a slot, then Match capacity. |
| Catch a stale response | [Timer FIFO](timer-fifo.html) | Select Two resets and follow the two words with tag 0. |
| Trace a delayed timer read | [Read channel](read-channel.html) | Choose One-clock stall and compare jobs 52, 53 and 64. |
| Stress a wrapping counter | [Timestamp experiment](timestamp-margin.html) | Set opposite read errors and compare the two pause decisions. |
| Separate identical reports | [Timing lab](window-pair.html) | Compare jobs 6, 35 and 39, then turn off the bit. |
| Test unseen reports | [Seven futures](fallback-map.html) | Toggle the budget between 1,569 and 1,570 clocks. |
| Find the causal limit | [Five-case proof](late-feedback.html#proof) | Compare 709 and 710 clocks. |
| Change the last two pauses | [Late feedback](late-feedback.html) | Compare Same reports A and B. |
| Choose a sampling time | [Report timing lab](sample-time.html) | Compare Original local failure with Two switches. |
| Compress a timing report | [One bit of history](pause-history.html) | Try Bit benefit, Bit penalty and Local failure. |
| Limit the worst loss | [Pause tradeoffs](pause-frontier.html) | Compare 587 and 588 clocks for the same report of 962. |
| Test a launch offset | [Launch phase atlas](launch-window.html) | Compare One clock early and Worst transfer. |
| Revise a committed schedule | [Decision window](pause-revision.html) | Select Delay to job 21 or toggle the 943 → 944 boundary. |
| Trace a mid-batch change | [Switch timing lab](calendar-switch.html) | Select Same readings, then move the boundary from 2 to 64. |
| Change memory timing | [Compare calendars](phase-gaps.html#transfer) | Try Stationary peak, then Guard costs 708. |
| Compare one and two readings | [Paired timing panel](phase-gaps.html#paired) | Switch between the largest gain and loss. |
| Debug a sensor error | [Feedback panel](phase-gaps.html#feedback) | Move the offset from +1 to +2 at the bin boundary. |

[Build and run](#reproduce-the-experiment) · [Verification](#what-is-checked) · [Scope](#scope)

## Can a correct matrix hide a reset fault?

[Follow a stalled memory request](stream-pins.html) and watch the mesh keep moving. A 16-byte stage cuts a synthetic run from 155 to 137 clocks despite three more blocked bus clocks. A deliberately faulty reset in a temporary build passes all 91 final-output comparisons. The pin checker exposes stale operands in 59 runs. [Reproduce the experiment](docs/STREAM_PINS.md) with `make stream-pins-check`.

## What survives a tile boundary?

[Compare 48 synthetic schedules](tile-carry.html) with the C++ mesh. Keeping only multiplier input bits across tiles cuts total flips from 3280 to 3120 on a dense row traversal, while the largest sample rises from 37 to 42. Both runs take 177 clocks. [Follow the two-tile counterexample](docs/TILE_CARRY.md) or run `make tile-carry-check`. Physical power remains unmeasured.

## Does a zero product reduce switching?

[Compare three multiplier input policies](operand-isolation.html) in the same C++ mesh. With alternating −1 and 0 against fixed −1, forcing both inputs to zero raises data transitions from 576 to 1,024. Retaining the previous nonzero pair gives 128 transitions but raises add-enable transitions from 8 to 64. All four outputs stay at 8. Run `make isolation-check` to reproduce the synthetic comparison. [Design and limits](docs/OPERAND_ISOLATION.md) explain why these counts alone cannot predict power.

## Can the first two jobs predict a later change?

[When is a timer slot free?](docs/REGISTERED_TIMER.md) A registered timer now feeds the C++ scheduler on each clock. Moving ownership into the register saves 188 clocks in one synthetic replay. Give the other design one extra slot and the advantage disappears in all 906 matched comparisons. [Try equal capacity](registered-timer.html) or run `make registered-timer-check`.

[Can a cancelled reading pass as new?](docs/TIMER_FIFO.md) Two resets reuse a one-bit tag. In a synthetic 64-job replay, a deliberately faulty tag-only receiver takes 59,114 clocks. Tracking the current queue slot keeps the correct pause and takes 58,778. [Inspect the response edges](timer-fifo.html) or run `make timer-fifo-check`.

[How long can a timer read take?](docs/READ_CHANNEL.md) In 12,197 synthetic batches that request the read, overlapping it with computation preserves all savings through 3,556 clocks. Blocking the next launch for just one clock slows 1,538 batches by up to 288 clocks. [Replay the reversal](read-channel.html) or run `make read-channel-check`. These are modeled timings.

[A late interval read](docs/LATE_READ.md) lets the controller revise its final pause when all count differences have ±4 clocks of uncertainty. Compared with the earlier timestamp policy under the same errors, 8,070 of 3,993,792 batch maxima improve and none increase. Particular readings can still cost more than the guard. [Try the two batches](timestamp-margin.html#readback) or run `python3 -B examples/late_read.py` after building the flight and feedback binaries.

[Timestamp margin](docs/TIMESTAMP_MARGIN.md) tests what happens when two counter reads each have ±2 clocks of error. Moving the start read eliminates 1,496 regressions against the guard on the synthetic grid. Twelve counterexamples rule out a six-clock margin for a single shared interval and replacement plan under the same constraints.

[One timing bit](docs/WINDOW_PAIR.md) separates two batches with identical reports. Across 3,993,792 synthetic batches, the early-switch peak drops from 1,714 to 1,524 clocks and the late peak stays at 1,570. Only 272 batches improve. [Try the collision](window-pair.html) or run `make late-feedback-check`.

[Revise the final pause](late-feedback.html) with one optional duration report. At phase 2,017 this reaches the [causal lower bound](docs/CAUSAL_FEEDBACK.md) of 710 clocks of worst excess across 990 late switch pairs. Across the other 2,111 phases the [guard for unseen reports](docs/FALLBACK.md) lowers peak excess from 1,658 to 1,570 clocks. It increases excess on 13,266 batches. Run `make late-feedback-check`.

[Decide the last two pauses later](late-feedback.html). Across 990 late switch pairs at phase 2,017, waiting for job 39 lowers worst excess from 858 to 732 clocks. [Reproduce both bounds](docs/LATE_FEEDBACK.md) with `make late-feedback-check`. The new plan loses on 259 pairs.

[Move the first reading](sample-time.html) and [audit both switch directions](docs/SAMPLE_TIME.md) with `make sample-time-check`. Moving a one-bit check to job 11 and fitting both directions cuts the worst local excess from 750 to 588 clocks at the same 1,288-clock full peak. Two switches can still raise local excess to 1,116.

[Compare one bit with six timing bins](pause-history.html) and [verify the lower bound](docs/PAUSE_HISTORY.md) with `make pause-history-check`. With a local limit of 588 excess clocks, the one-bit controller matches the full-bin peak of 1,280 using 12 instead of 33 valid pairs. Tightening the limit to 572 exposes an 82-clock penalty.

[Explore the pause tradeoff](pause-frontier.html) and [reproduce the lower bounds](docs/PAUSE_FRONTIER.md) with `make pause-frontier-check`. In a synthetic 64-job batch, allowing the local peak excess to rise from 572 to 588 clocks lowers the full-period peak from 1,704 to 1,350. Two identical-report cases explain why finer bins alone cannot improve either bound.

[Replay a one-clock launch error](launch-window.html) and [check the phase sweep](docs/LAUNCH_WINDOW.md) with `make launch-window-check`. A shared controller reduces worst excess across phases 2,015–2,017 from 1,452 to 572 clocks. Its full-period peak rises from 1,590 to 1,704.

[Choose when to sample](pause-revision.html) and [reproduce the decision frontier](docs/PAUSE_REVISION.md) with `make pause-revision-check`. At delayed phase 2,016, one early pause and one reading lower worst excess from 744 to 546 clocks across 63 possible cuts. Starting one clock early gives a counterexample with 1,452 extra clocks.

[Replay a mid-batch switch](calendar-switch.html) or [check the two-future lower bound](docs/CALENDAR_SWITCH.md) with `make calendar-switch-check`. Across 13,305,600 switched cases per policy, the guarded controller reaches 1,686 clocks above the optimum. For that input it loses 504 clocks to a fixed plan. Compare both baselines and inspect the first changed job on the absolute clock.

## What if memory timing changes?

A 36-byte controller picks three pauses without knowing whether a slow memory slot moves. Training on both synthetic calendars reduces the stationary worst excess from 546 to 454 clocks and raises the moving peak from 1,234 to 1,248. [Compare the same launch on both calendars](phase-gaps.html#transfer) or [reproduce the trade-off](docs/PAUSE_TRANSFER.md) with `make pause-transfer-check`.

## Is a second reading worth the storage?

With accurate readings, two job durations cut mean excess over the offline optimum from 817.16 to 735.36 clocks across 4,224 synthetic batches. The table grows from 39 to 235 bytes. Both policies peak at 1,234 extra clocks with ±2 clocks of error. [Replay a 1,008-clock gain and a 924-clock loss](phase-gaps.html#paired) or [check the bound and compressed lookup](docs/PAIRED_PAUSE.md) with `make paired-pause-check`.

## How much is one timing observation worth?

[Replay the sensor boundary](phase-gaps.html#feedback) · [Controller design and lower bound](docs/PAUSE_FEEDBACK.md)

An eight-clock bin from the first job selects three pauses. Under ±2 clocks of reading error, the worst excess over a schedule with full information is 1,512 clocks for a lookup built for perfect readings and 1,234 for a 39-byte tolerant table. The fixed schedule reaches 1,248 and wins on some individual runs. Run `make pause-feedback-check` for the synthetic sweep and counterexamples.

## Can one schedule handle an unknown launch phase?

[Plan three pauses](phase-gaps.html#finite) · [Reproduce the search](docs/FINITE_SCHEDULE.md) · [Synthetic trace](examples/split-pauses.json)

A 64-job experiment searches 39,711 ways to place three two-clock pauses. Against the fastest placement for each phase and setup policy, the worst excess drops from 1,854 clocks with even spacing to 1,248 with pauses after jobs 17, 32 and 51. Some runs still get slower. Run `make finite-check` to compare a Python planner with a backward C++ solver and replay the worst cases.

## Where should six idle clocks go?

[Compare scheduler gaps](phase-gaps.html) · [Reproduce the false winner](docs/PHASE_GAPS.md)

Moving six idle clocks from three short gaps to one midpoint pause reverses the faster policy at 277 of 2,112 starting phases in a synthetic 64-job sweep. The explorer shows why a repeated clock phase can predict the wrong winner when the next gap is still several jobs away. Run `make phase-gaps-check` to rebuild the timing table and check the counterexamples.

## What happens when the next job starts immediately?

[Explore back-to-back jobs](phase-chain.html) · [Reproduce the phase graph](docs/PHASE_CHAIN.md)

A 40-clock lead on job one becomes an 832-clock loss after 64 jobs. In a moving-latency simulation, 199 of 1,056 start phases reversed the winner predicted by independent starts. The driver checks individual C++ flights against a Python calendar, then finds repeated launch phases to project longer sequences.

## Can eight setup clocks save forty?

[Slide the launch time and vary plan reuse](phase-setup.html) · [Reproduce the controls](docs/PHASE_SETUP.md)

A delayed retry can miss a slow memory slot. In one trace, adding eight clocks of setup moved commit from 925 to 885. Waiting with the same delay also finished at 885. Across 3,072 initial-phase settings, scanning the plan and loading thresholds cost 56,792 clocks versus waiting. Three writes alone fit under the existing stalls in every tested setting.

## Would you issue request 20 at clock 571?

[Compare both schedules offline](phase-progress.html) · [Reproduce the progress study](docs/PHASE_PROGRESS.md)

The same decision saves 32 clocks when a slow phase moves and costs 26 when it stays fixed. A bank-aware plan lets the C++ model use job progress instead of an absolute request count. Across 1,280 targeted settings on new shapes, progress saved 328 simulated clocks versus waiting. Across a separate 3,072-setting initial-phase sweep it saved just six. The policy remains opt-in.

## What if the initial bank hint is wrong?

[Change the hint error rate](phase-drift.html#hint) · [Timing and workload results](docs/PHASE_HINT.md)

On 135,168 synthetic 3×3 jobs with equally frequent exact and ±1 offsets, the adaptive scheduler cost 1,188 clocks in total versus waiting. Checking the first live transfer before allowing a probe saved 300 clocks versus waiting. The guard missed profitable probes when hints were accurate and lost time on a 29-grant workload. Run `make phase-hint-check` to reproduce the comparison.

## Can past replies tell us when to probe?

[Replay an 80-clock reversal](phase-drift.html#policy) · [Held-out timing study](docs/PHASE_POLICY.md)

A C++ controller uses completed transfers to decide whether to issue at the first predicted wait. On 45,056 held-out jobs, the same-edge rule saved 762 simulated clocks in total versus waiting. Probing every first wait cost 10,864. The rule still lost 884 clocks in the fixed-bank subset. Run `make phase-policy-check` or switch the change clock from 394 to 398 in **Test the rule** to see why identical observations can lead to opposite outcomes.

## When is a probe worth the risk?

[Compare probe costs](phase-drift.html#probe) · [Reproduce the paired experiment](docs/PHASE_PROBE.md)

Sending a real request at the first predicted wait saved eight simulated clocks after a phase change and cost 40 when the bank stayed fixed. In the replay, select **8 saved or 40 lost** and move the probability slider from 83% to 84%. Run `make phase-probe-check` for the full comparison, including a case where backpressure hides the probe result.

## Can a controller hide its own prediction error?

[Move the slow phase](phase-drift.html) · [Replay two identical traces with opposite performance effects](docs/PHASE_DRIFT.md)

When a slow bank phase moves, restarting on a contradictory reply can cut the simulated commit from 717 to 555. But a controller that skips a phase can also lose the evidence it needs. Run `make phase-drift-check` to reproduce both cases, including a pair with identical observations where the same policy saves 118 clocks in one run and costs eight in the other.

## Did memory slow down or was the receiver busy?

[Learn from replies](retry-modes.html#learning) · [Reproduce the failure and compare sensors](docs/PHASE_LEARNING.md)

A reply was ready at clock 188 and accepted at 189. Treating that one clock as memory delay moved the simulated commit from 535 to 651. Using observed READY history preserved the slow phase and finished at 495. Run `make learn-phase-check` to test both policies and the cost of delaying a decision. A hint outside the assumed range can still hurt.

## Can waiting one clock finish a job sooner?

[Compare issue policies](retry-modes.html#experiment) · [Replay the counterexample and timing bound](docs/PHASE_WAIT.md)

An optional C++ gate delays a bank request at a predicted slow phase. Exact timing reduced a registered run from 607 to 451 clocks on the commit timeline. A one-clock prediction error in another run pushed its commit from 481 to 759. Run `make phase-wait-check` to compare 163,840 simulations with an independent calendar and the offline explorer. The timing bound assumes one slow phase and a single outstanding live request. The controller receives the prediction as an input.

## How can a 39-clock lead turn into an 84-clock penalty?

[Explore eight READY patterns](retry-modes.html) · [Replay the bank timing and see the minimum proof](docs/RETRY_MODES.md)

A shifted issue can hit the same slow bank phase on four successive requests. In 100 of 20,480 modeled pairs, a response arrived earlier but the result committed later. The new seven-position recorder locates the first earlier grant in all eight tested patterns using 84 bits per pair. A ninth pattern exposes the limit. Run `make retry-modes-check` for the full clock comparison.

## Which trace swaps can change an answer?

[Try the swap inspector offline](retry-swaps.html) · [Reproduce the comparison](docs/RETRY_SWAPS.md)

Swap direct responses 3 and 5 under alternating READY. A debugger trained with READY always high can report no earlier response when grant 4 was earlier. Across 1,075,200 modeled swaps, fitting two-bit tags to both timing catalogs reduced wrong answers from 22 to zero. It still missed 99,906 payload changes. Three-bit tags caught every change to the five samples. Run `make retry-swaps-check` to compare all five policies against the independent clock calendar.

## Can a damaged trace pass the count check?

[Inject a replay offline](latency-order.html#integrity) · [See the proof and results](docs/RETRY_INTEGRITY.md)

Losing a block and copying another can leave 15 records and a convincing wrong answer. A repeating two-bit counter missed every four-record replay. A square-free pattern at the same tag width caught all 3,153,920 modeled block faults and accepted all 2,560 clean pairs. Run `make retry-integrity-check`. The swap example shows how reordering can still fool the decoder.

## How many timestamps does the debugger need?

[Try a 5-bit collision](latency-order.html#capture) · [Reproduce the minimum](docs/RETRY_CAPTURE.md)

Recording all 15 response clocks at five bits can hide which grant first returned earlier. For 2,560 synthetic timing pairs, six bits at just five selected positions resolve every case. This trims paired timestamp payload from 180 to 60 bits at the same six-bit width. Run `make retry-capture-check` to test the online sampler against full traces.

## Which bank request changes the result time?

[Inspect the 15 grants offline](latency-order.html) · [Follow grant 7](docs/LATENCY_ORDER.md) · [Check a latency table](latency_order.py)

A signed 3 × 3 retry trails for six responses, then finishes 36 clocks earlier. With bank delay fixed at 24 both runs commit at 445. Switch between the original and padded latency tables to see how preserving reply order affects cost. Run `make latency-order-check` to replay the comparisons.

## Can waiting one clock make a retry finish sooner?

![Two READY phases reverse the effect of a one-clock delay](examples/free-slot.svg)

The same signed job commits 62 clocks later with registered slot feedback. Move the three READY pulses by one clock and the delay saves 60 clocks. Grant 75 hits a slow memory phase in both examples. [Follow the two traces and reproduce 409,216 paired comparisons](docs/FREE_SLOT.md) with `make free-slot-check`. These are synthetic model clocks.

## What happens when reset cancels the retry too?

[Inspect both reply slots](double-reset.html) · [Reproduce the comparison](docs/DOUBLE_RESET.md) · [See the timing sweep](examples/double-reset.svg)

Reset takes priority over a simultaneous discard. Two cancelled replies can then occupy both slots. In one synthetic case a retry at clock 29 hits a slow memory phase and publishes at 97. Waiting until 30 publishes at 33. Run `make double-reset-check` to check both admission rules against the independent calendar.

## Can the result be ready while a cancelled reply is still pending?

[Step through both timings](retirement.html) · [Reproduce the comparison](docs/RETIREMENT.md) · [View the graph](examples/retirement.svg)

Delaying the cancelled reply by one clock lets the retry take the only available return slot for the next 64 clocks. The result appears at clock 27 instead of 91, yet the port reaches quiet only three clocks earlier. Run `make retirement-check` to verify every clock after publication and the stability of the signed result.

## Should a reset wait for a cancelled reply?

[Inspect the two return policies](response-restart.html) · [Read the experiment](docs/RESPONSE_RESTART.md) · [View the graph](examples/response-restart.svg)

The tagged retry can issue nine clocks earlier and still finish 24 clocks later when another request lands on a slow memory slot. Change the latency and tagging saves 88 clocks instead. The modeled payload capacity rises from 4 to 8 bytes. Run `make response-restart-check` to compare the C++ traces with Python schedules and verify the graph.

## Why can losing two more bytes save twelve clocks?

[Compare reset times and port widths](panel-restart.html) · [Reproduce the traces](docs/PANEL_RESTART.md)

Move reset from clock 16 to 17 in the signed 3 × 3 example. Discarded input rises from 10 to 12 bytes, yet commit moves from 153 to 141. The retry now samples read READY high and takes a shorter path. With immediate launch both runs commit at 141. Run `make panel-restart-check` to check the input ledger and replay. This software model accepts resets through the first would-be bank grant.

## Which read survives a reset?

[Move reset across a held request](launch-restart.html) · [Run the example](docs/LAUNCH_RESTART.md)

Reset wins even when memory is ready. The scheduler retries the same matrix while the memory pins keep advancing. In 28 of 40 synthetic cases, shifting the old timeline predicted the wrong first offer or acceptance. Run `make launch-restart-check` to compare the live C++ traces with a Python timing model and fresh runs at the correct pin phases. This mode stops accepting resets after the first data transfer.

## Can a reset leave a launch decision alive?

[Toggle the pins](launch-gate.html) · [Reproduce the four-edge failure](docs/LAUNCH_GATE.md)

A deliberately faulty controller keeps a lookup alive across reset. It enables loads at edge 7 instead of 9, yet both controllers agree at edge 9. Run `make launch-gate-check` for the quick regression. The full sweep compared the C++ start gate with an independent Python clock model across all 406,458 supported configurations and found no output mismatch. This covers the isolated software controller under arbitrary pin sequences. Full-system reset behavior and RTL require separate checks.

## What does one observation clock cost?

[Step through 39 packets](launch-risk.html#registered) · [Timing contract and results](docs/LANE_WATCH.md#registered-read-observation)

In one synthetic 4 × 4 run, giving read READY its own clock moves completion from 470 to 506. The first response sample moves by one clock and changes the branch taken. Retuning restores 470 on this trace. Under a 60-clock slowdown limit across both read phases, the best registered rule ties a shared rule at 520 worst-case clocks. The shared rule needs no idle read pin and causes zero slowdown.

Run `make read-phase-check` and `python3 -B read_phase.py 4 3 row 60 --check`. Try 59 to see why a controller must sometimes skip the observation entirely. The bounds cover the specified periodic model and controller family.

## Can a one-clock shift break the slowdown limit?

[Compare both read phases](launch-risk.html#phase) · [Replay the 82-clock failure](docs/LANE_WATCH.md#alternating-read-phase)

Select **4 × 4, K = 3, row** and set the limit to **60**. Moving read READY from even to odd clocks keeps bandwidth constant. The same launch rule now costs up to 82 extra clocks. A C++ controller samples the idle read pin at clock one and bypasses the rule when high. Across both phases the maximum penalty returns to 60 and the worst finish falls from 524 to 518 clocks. A shared rule meeting the limit finishes in at most 520.

Run `make build/flight` then `python3 -B read_phase.py 4 3 row 60 --check`. This synthetic experiment assumes idle READY is visible and alternating. The bypass shares an existing decision or sampling edge. A registered pin could add latency.

## Choose a launch rule under a slowdown limit

[Move the limit](launch-risk.html) · [Reproduce the search](docs/LANE_WATCH.md#slowdown-budget)

Suppose no run may take more than 52 extra clocks compared with an immediate launch on the same memory trace. For the 2 × 2 array with K = 1 and the row job, sampling READY brings the worst finish from 176 down to 172 clocks. Allow two more clocks of slowdown and a fixed wait wins at 170. The matrix stays the same throughout.

Run `python3 -B launch_risk.py 2 1 row 52` for the chosen mask, decision delay and two replay inputs. Run `make launch-risk-check` for C++ replays, tests and offline data checks. The bounds assume a fixed read alignment, synthetic periodic ports and up to two latency changes.

## Can a tighter deadline still mean a slower run?

[Compare identical workloads](fixed-launch.html) · [Reproduce the timing search](docs/LANE_WATCH.md#fixed-product-launch)

A 2 × 2 array computes the same signed 3 × 4 output in the same tile order. A seven-bit controller reads idle READY and decides when to start. In this synthetic example it reduces the worst completion count from 292 to 290 clocks. For a particular pair of memory timing changes, it can **lose 74 clocks**. For another pair it saves 74.

Run `make fixed-launch-check`, then open the offline page and try **Lose 74 clocks**. The adaptive schedule accepts the first packet sooner and still finishes later. The comparison assumes visible idle READY and up to two phase changes. It measures simulated clocks, with no frequency or area estimate.

## Which launch survives a second delay change?

[Inspect the two changes](latency-pair.html) · [Reproduce the bound](docs/LANE_WATCH.md#two-latency-steps)

On a 4 × 4 array with K = 5, the extra-column test has the shorter worst case when the delay pattern can shift once (658 vs 662 clocks). Allow two shifts and the extra-row test wins (674 vs 676). This choice is useful only when either diagnostic is acceptable. They compute different output shapes.

Run `make latency-pair-check`. In the offline page, select **Column worst case** and move the second change from clock 604 to 605 to 606. The finish jumps from 658 to 676 and back to 658. The original schedule ended its grants at 597, so searching only that schedule would miss this boundary. All times are synthetic model results.

## One clock later, 60 clocks sooner

[Move the latency step](latency-step.html) · [Reproduce the counterexample and bound](docs/LANE_WATCH.md#one-latency-step)

When a memory delay pattern changes on clock 59, a new request uses it immediately. Change the pattern on clock 60 instead and that request keeps its old due time. The same 4 × 4 simulation with K = 5 finishes in 658 and 598 clocks respectively. The matrix matches in both runs.

Run `make latency-step-check`. The sweep checks 35,928 step times and alignments against C++ replays. A set of 24 directed cases shows why no rule in this three-read launch model can guarantee fewer than 658 clocks with one possible phase change. These are synthetic cycle counts.

## What if the packet latency pattern starts at an unknown point?

[Explore the four rotations](selector-phase.html) · [Replay the first packet](docs/LANE_WATCH.md#hidden-latency-phase)

On a 4 × 4 array with K = 5, reusing the original launch rule takes up to 652 clocks. A single rule optimized across all four latency rotations brings that down to 628, matching the worst time achievable with advance knowledge of the rotation. The price is a slower worst case at rotation zero, from 608 to 620.

Run `make selector-phase-check`. In 15 of 24 groups, knowing the rotation improves the bound. Try **When knowing helps** for an eight-clock gap. Each run uses a fixed synthetic latency rotation. Results are simulated.

## Can a later launch finish sooner?

[Compare three launch rules](selector-jitter.html) · [Reproduce the timing experiment](docs/LANE_WATCH.md#variable-lookup-waits)

A lookup can stall between READY samples. On the 2 × 2 serial example, varying those waits breaks a 212-clock bound even though the matrix is correct. Allowing a three-clock decision delay restores the bound with a two-bit rule. The first packet is issued later and accepted earlier.

Run `make selector-jitter-check`. Searching delays of one through three clocks reduces worst-case time in nine of 120 synthetic groups. Select **Trade bits for time** to see a 4 × 4 case improve from 620 to 608 clocks while one rotation gets slower. A separate [latency rotation](docs/LANE_WATCH.md#stress-test-outside-the-search) pushes the same rule to 652 clocks. Graph bits exclude delay logic. All times are simulated.

## Can one extra clock reject a valid test?

[Replay the failing phase](selector-lookup.html) · [Run the timing comparison](docs/LANE_WATCH.md#lookup-timing)

The same periodic READY signal reads as `100` on clocks 1, 2, 3 and `101` on clocks 1, 3, 5. The original controller accepts the first history and rejects the second. This happened on 24 of 480 synthetic starting phases when a table lookup took one extra clock. A graph optimized jointly for both timings completed every replay. That flexibility costs time in nine of 120 groups.

Run `make selector-lookup-check`. In the explorer, choose **Same bound, different rules**. On a 4 × 4 array with K = 5, separate programs each guarantee completion within 608 simulated clocks. One program covering both timings needs 620. The gap is fixed within a run.

## Can pruning discard a faster controller?

[Trace a shared decision](selector-dag.html) · [Reproduce the search and a failure](docs/LANE_WATCH.md#sharing-branches)

A 6 × 6 array with K = 2 has 18 bits to store a rule for choosing a lane test. Compressing the previous tree finalists gives a worst case of 550 clocks. Searching before discarding alternatives finds a rule that reuses one comparison at two depths and finishes in **548 clocks**. At 24 bits the gap disappears. The difference occurs because two otherwise equivalent choices can have different storage costs when combined with another branch.

Run `make dag-check` to reproduce the C++ replays and independent search. Of 120 synthetic groups, only two benefited from changing the search order. Select the 2 × 2 example to see why skipping a read with identical targets can reject a valid history.

## What fits in a 64-bit selector?

[Try the ROM budget slider](selector-rom.html) · [Reproduce the experiment](docs/LANE_WATCH.md#selector-storage)

A 2 × 2 array with K = 2 can choose a lane test in advance and finish in at most 194 clocks. Observing up to three READY bits cuts that bound to 182 clocks, but the rule takes **65 bits** with separate operation and branch fields. Give it only 64 and the best fitting rule needs 190 clocks. A dense encoding stores the same seven terminals in **52 bits** and recovers 182 clocks. Try moving the slider one bit to the right. Both layouts now fit.

Run `make rom-check` to compare a Python planner against exhaustive small trees and replay both packed formats in C++. The limit mattered in just 3 of 120 synthetic groups. Both layouts assume a one-clock decision delay. The bit counts cover the ROM payload alone.

## Can a later request return sooner?

[Replay the register experiment](selector.html) · [Run the controller and inspect its limits](docs/LANE_WATCH.md#registered-selection)

A one-clock selector changes which memory slots a test reaches. On a 4 × 4 array with K = 5, reusing the zero-delay policy takes up to 632 clocks. Replanning for the register brings this down to **608**. Open the downloaded page at mask `00110`. The first grant moves from clock 43 to 45, yet the first response arrives at 47 instead of 52.

Run `make selector-check` to compare the C++ selector against exhaustive launch schedules. The 5 × 5 case shows the cost of choosing at runtime when a test could be prepared in advance.

## Is it worth waiting for the memory port?

[Try the READY decisions](ready.html) · [Inspect the timing experiment](docs/LANE_WATCH.md#paying-for-observations)

On a 4 × 4 array with K = 5, launching the column test immediately takes up to 620 clocks. Always observing three bits first raises that bound to 632. Stopping after one or two observations lowers it to **604 clocks**. Every path still runs the column test. The first read lands in a different slot of the memory schedule.

Open `ready.html` locally and try **Observe 0**, then restart and try **Observe 1**. The [planner](ready_plan.py) computes the decision tree offline. Run `make ready-plan-check` to replay the launch options with the C++ simulator and independently enumerate causal schedules.

## Which test fits a deadline?

[Compare the timelines](lane-watch.html#planner) · [Reproduce the experiment](docs/LANE_WATCH.md#planning-with-an-unknown-phase)

Two tests can catch the same corner swap and finish on different clocks. With a 2 × 2 array and K = 3, the 20-packet test takes 262 clocks. The 24-packet test finishes in 244. The [Python planner](corner_plan.py) predicts the cost from bank conflicts and periodic port availability before either test runs.

Open the downloaded HTML, select **K = 1** and **Serial · 0001**, then slide the phase. Choose the row for a 100-clock deadline. Choose the column to stay within two clocks of the faster test at every phase. Run `make corner-plan-check` to compare the predictions with the C++ model.

## Why did a bad input pass the matrix test?

[Try the corner test](lane-watch.html#corner) · [See the coverage and cost tables](docs/LANE_WATCH.md#can-a-final-matrix-certify-a-swap-test)

A one-cell tile can hide a swap because 3 × (−3) and (−3) × 3 agree. Add a test row or column and check the extra outputs. On the 2 × 2 elastic example, the row exposes the swap in 100 clocks and the column takes 104. At 3 × 3 the column wins, 247 to 254. Run `make corner-check` for the synthetic C++ injections and independent Python predictions.

## Which read reached each lane?

[Replay a same-clock swap](lane-watch.html) · [Reproduce the experiment and compare storage](docs/LANE_WATCH.md)

After extracting the ZIP, open `lane-watch.html` and select **Separate banks**. Both reads issue at clock 12. Their values and timestamps match, but the original lane numbers reveal the swap at clock 15.

In 192 synthetic swaps of equal values with their labels attached, tracking the issue clock caught 96. Adding a lane ID caught all 192. Choose **Bytes only** to leave both labels behind. The swap becomes invisible until a different test pattern distinguishes the bytes. Run `make lane-watch-check` to rebuild and verify the comparison.

## Can the right sum hide a cancelled read?

[Compare bus and mesh inputs](input-watch.html) · [Reproduce the fault](docs/INPUT_WATCH.md)

At clock 10 the bus accepts request 6 while a faulty mux forwards request 2. Both carry the same numbers. Tracking the issue clock at the mesh catches 22 substitutions with identical bytes in a 288-run simulation. Another 22 value-only copies remain invisible because their labels also match. Run `make input-watch-check`.

## Should a restarted tile wait for the old read?

[Compare 1,176 pairs of timelines](link-watch.html) · [Reproduce reset arbitration](docs/LINK_WATCH.md)

Allowing a new request before the old reply is discarded saves eight clocks in one example and costs two in another. The model reserves eight versus four payload bytes. A clock-by-clock ownership check catches 213 reversed priority decisions, including 45 collisions with the second live read. Run `make link-watch-check`.

## Can a missing bank request leave every multiply on time?

[Replay a missed refill](bank-watch.html) · [Reproduce the bank experiment](docs/BANK_WATCH.md)

At clock 3 a response leaves the register. A faulty controller waits one clock to issue the next read. Under backpressure both runs finish in eight clocks, with identical accumulator samples. Checking the grant lanes detects all 220 injected delays, including 137 with unchanged mesh samples. Run `make bank-watch-check`.

## Can a larger buffer slow down a multiply?

[Compare prefetch policies](cache-boundary.html#stage) · [Reproduce the timing reversal](docs/STAGING_WATCH.md)

Increasing staging from one to two bytes raises the runtime from 25 to 27 clocks in a small synthetic example. A blocked early read takes the next write slot. Deferring a fresh read on the last multiply saves two clocks here, but shifting write readiness by one clock makes the same change cost two clocks. Run `make staging-watch-check` to replay the sweep and 56 timing faults that preserve the matrix.

## Can an extra read disappear from the runtime?

[Inspect a lost cache hit](cache-boundary.html) · [Reproduce the experiment](docs/CACHE_BOUNDARY.md)

Two runs finish in 202 clocks with identical matrices. One reads 76 bytes, the other 84. A new multi-tile check predicts cache reuse independently and catches the extra request on clock 152. In a synthetic sweep it caught all 210 discarded hits, including 19 that left runtime unchanged.

## Can the dot product be right on the wrong clock?

[Step through a shifted hold](cadence.html) · [Reproduce the independent timing check](docs/CADENCE.md)

Moving a hold from clock 4 to clock 3 leaves the sum at 32 and the duration at seven clocks. Both arithmetic guards follow the same enable as the mesh. The single-tile monitor predicts the next advance from accepted bytes and the stall policy. It flagged 288 of 288 synthetic timing mutations with no alarms on 96 controls. Try reset at clock 4 to see which failures survive a restart.

## Can the recorder catch +257 without a wider trace?

[Explore missed pairs](sum-guard.html) · [Reproduce the guard comparison](docs/SUM_GUARD.md)

Repacking the four readings leaves room for a second check at 36 bits. It catches the previously hidden +257 error. Across a dense synthetic 16 × 16 sweep, it caught 120,144 of 130,560 opposite pairs. A 41-bit alternative caught all the tested pairs but missed a single +67,591 change that the narrower guard detected. Both missed a shifted hold until the controller schedules were compared.

## Can the final matrix hide a one-clock error?

[Step through the capture](flight.html) · [Run the experiment](docs/FLIGHT.md)

A C++ recorder caught 6059 becoming 6060 at clock 368, even though the next advance cancelled the error. The five saved frames cross a 36-clock gap between tiles. On this synthetic job, continuous signatures plus the window use 2,872 calculated payload bits versus 10,400 for continuous inspection. Switch to +257 to see a real miss in the same model.

## Can a rerun point to the wrong pair?

[Switch faults between executions](compact.html) · [Reproduce the 36-bit recording](docs/COMPACT.md)

A second run can move the fault while leaving three exact sums unchanged. Recording four residues on the original edge reduced the calculated payload from 113 to 36 bits per clock. It uniquely identified all 97,920 injected pairs across three synthetic jobs. Try the three-cell example to see the limit of the two-omission assumption.

## Which two cells missed their additions?

[Compare candidate pairs](pair-faults.html) · [Run the experiment](docs/PAIR_FAULTS.md)

A third weighted sum raises the recording budget from 68 to 113 bits per clock. In a mixed signed workload, it raised unique diagnoses from 209 to 31,402 of 32,640 injected pairs. Toggle the four cells to see why two different faults can still leave identical evidence.

## Can a correct event count hide a wrong matrix?

[Try a cancellation](mac-loss.html#moments) · [Reproduce the arithmetic checks](docs/SUM_MOMENTS.md)

In seven synthetic C++ jobs, skipping only the addition left every product count intact. Two accumulator sums located all 2,306 single omissions that changed the answer. At 16 × 16 their calculated payload is 68 bits per clock. Omit three additions together to see both sums match despite three wrong cells.

## What if one cell misses a product while the mesh keeps moving?

[Replay a missing MAC](mac-loss.html) · [Run the fault study](docs/MAC_LOSS.md)

A one-bit tile progress signal fell on 40 of 4,523 injected single MAC omissions. A nine-bit counter recording located all 4,523 on the affected clock. Switch to an addition-only error to see an incorrect sum pass the counter check. Then omit three events and watch the decoder point at the one cell that worked.

## Where should a timing monitor sample the array?

[Edit a tap layout](tap-plan.html) · [Reproduce the sweep and minimum proof](docs/TAP_PLAN.md)

Input and corner activity miss 4,200 advances in a sweep of 32,768 shapes. Two C++ observers catch all of them. The tile planner selects at most 14 extra product counters at a time from a shared set of 105 positions. Remove a tap in the 3 × 3 example to reproduce the original blind spot.

## Can a trace distinguish a timing error from a damaged recording?

[Try the two explanations](masked.html#witness) · [Run the diagnostic](docs/PHASE_EVIDENCE.md)

Across 72 simulated timing exchanges, the memory port never reveals which event occurred. A second bit combining input activity and the final cell’s product count separates all 72 pairs at depth nine. Try the depth-one counterexample to see why the decoder must sometimes return `ambiguous`.

## Can two schedules leave identical register traces?

[Explore the depth-nine example](masked.html#phase) · [Reproduce it and read the proof](docs/MESH_PHASE.md)

Moving an advance one clock earlier leaves all 549 recorded cell samples unchanged on a zero input. The optional C++ replay flag `--phase` samples one bit per clock from the mesh. At depth nine it distinguishes all 18 adjacent timing exchanges on this input. The five standard CSV fields distinguish ten. Run `make mesh-phase-check` to repeat the study.

![What each timing check detects](examples/mesh-phase.svg)

## What happens when the array moves during a hold?

[Inspect the timing](masked.html#holds) · [Reproduce the comparison](docs/HOLD_TIMING.md)

A late advance can restore the expected sum on a clock when every register must stay fixed. Compare the previous observation with the current one to see the change. With zero operands, checking every sum misses all 4,620 adjacent timing swaps. Checking valid bits across the mesh detects all of them for this tile.

![Timing of the valid signals at PE (1,1)](examples/hold-timing.svg)

## Can a changed input look like a faulty multiplier?

[Compare pins and register CSV](masked.html#capture) · [Reproduce the comparison](docs/CAPTURE_IMPORT.md)

Two C++ runs differ from a saved trace at the same nine clock and cell coordinates. Recomputing the expected registers from each run’s pins separates them. One matches all 54 samples. The other still has four wrong sums. Open section 03 offline to inspect the first difference or load your own six-edge pair.

## How can all 25 outputs pass with a faulty multiplier?

[Replay the first error](masked.html) · [Run the experiment](docs/MASKED.md) · [Get the six-edge input](examples/masked-case.json)

At clock 100 a temporary C++ build reads −128 as 128. The intermediate sum jumps from an expected −252 to 260. The final matrix still matches. Explore the 256 smaller and full-depth inputs to see why checking just one cell can give a false pass.

![Reference and injected sums in the corner tile](examples/masked.svg)

[Inspect a stale refill](peer-audit.html#refillFault) · [Reproduce the output register fault](docs/STORAGE_AUDIT.md)

**Start here** · [Split a three-clock stall](trace-reader.html#splitStall) · [Compare output storage](trace-reader.html#outputBuffer) · [Hold one reply](trace-reader.html#sinkStall) · [Vary read latency](trace-reader.html#latencyJitter) · [Check both deadlines](trace-reader.html#dualDeadline) · [Share the port](trace-reader.html#sharedDeadline) · [Choose port timing](trace-reader.html#serviceSearch) · [Check late resets](trace-reader.html#recoveryGrid) · [Test a deadline](trace-reader.html#resetDepth) · [Size the ring](trace-reader.html#ringSize) · [Compare finish times](trace-reader.html#bufferedRead) · [Reads across reset](trace-reader.html#readState) · [Explain a read wait](trace-reader.html#reloadWait) · [Reuse idle slots](trace-reader.html#spare) · [Compare restart timing](trace-reader.html#spillSource) · [Inspect a cancelled job](trace-reader.html#generations) · [Diagnose one output](trace-reader.html#cell) · [Follow one multiply](#try-the-counterexample) · [Build and run](#reproduce-the-experiment) · [Review the checks](#what-is-checked) · [Scope](#scope)

## Can a single counter cover an entire tile?

[Replay interrupted writes](tile-origin.html#sharedPhase) · [Check the coverage argument](docs/SHARED_PHASE.md)

On a synthetic 9 × 17 output, sharing a counter cuts logical phase state from 26 bits to 3. Both selectors catch all 64 persistent byte faults by transfer 68. Repeated mid-tile resets expose the cost of sharing.

![Phase storage and repeated aborts](examples/shared_phase.svg)

## When does a rotating address check miss 12 of 16 faults?

[Step through the transfers](tile-origin.html#laneRotation) · [Run the experiment](docs/LANE_ROTATION.md)

On an 8-byte port ready once every four clocks, a clock-based selector visits only two lanes. Tracking visits separately for each half of a tile catches all 16 persistent byte faults in separate synthetic runs by transfer 16. Both policies check one destination per accepted transfer.

![First detection for each faulty byte offset](examples/lane_rotation.svg)

## How can a correct result hide a routing fault?

[Redirect two writes](tile-origin.html#addressWatch) · [Reproduce the address sweeps](docs/ADDRESS_WATCH.md)

Two words both hold 5. Swapping their destinations leaves the matrix unchanged. On the 8 B port, checking the first address of each INT32 word caught all 120 word swaps with 16 comparisons. The same policy caught only 888 of 2,016 individual byte swaps. Switch the timing in the replay to see which faults occur beyond the address tap.

![Write-address coverage across two fault models](examples/address_watch.svg)

## Can two different faults produce the same output?

[Compare the two replays](tile-origin.html#snapshotCheck) · [Run the bank experiment](docs/SNAPSHOT_CHECK.md)

The same final matrix can come from two producer errors or from producer errors followed by a bank swap. One extra record distinguishes zero from two changed bytes in this example. With less evidence the checker reports a range. The 4 × 4 sweep detected all 116 unequal word swaps and exposed four equal swaps that data alone cannot reveal.

![Same published result with different accepted values](examples/snapshot_check.svg)

## What if the first byte is already wrong?

[Replay a split write](tile-origin.html#storeReference) · [Reproduce the fault sweep](docs/STORE_REFERENCE.md)

On a three-byte port, a wrong byte stays stable through two waits. The arithmetic monitor catches it on acceptance at clock 35. Moving reset from 35 to 36 leaves the same final matrix but changes which bytes were accepted. Keeping up to three expected bytes cuts reference dot products from 308 to 154 on the clean synthetic run. Both modes take 846 accelerator clocks.

![Accepted write and reference work](examples/store_reference.svg)

## Can a bad write leave the right answer?

[Change one clock of a held write](tile-origin.html#storeWatch) · [Run the live C++ checks](docs/STORE_WATCH.md)

The output can change while it waits and recover before acceptance. Compare an exact checker with a seven-bit signature on a 64-bit offer. Both catch every one-, two- and three-bit change in the replay. The signature misses 10,416 of the 635,376 four-bit changes. Neither checker needs a clock log.

![Two transient writes at clock 19 with identical accepted bytes](examples/store_watch.svg)

## Why did a wider port slow down the mesh?

[Inspect clock 43](tile-origin.html#port) · [Run the port audit](docs/PORT_CAPTURE.md)

With an 8-byte stage, widening the port from 8 to 9 bytes raises the synthetic job from 381 to 399 clocks. A 9-byte stage restores 381. The full transfer audit also catches a held write that changes and recovers before acceptance. The result matrix and compact mesh record miss it.

![The first tile transition with three port and staging configurations](examples/port_capture.svg)

## Which output tile left the trace?

[Find the missing tile number](tile-origin.html) · [Reproduce the reset failure](docs/TILE_ORIGIN.md)

Six different full tiles can produce the same 15 bytes. A protected rank in the reset sample identifies the attempt and cause in all 5,136 synthetic cases, including clipped edges and retries. A binary rank resolves 5,095. This assumes a reset-aligned frame and at most one incident. Run `make tile-origin-check` to replay the C++ job and catch a pending product that survives a faulty reset.

## Did the mesh fail or did the recorder flip a bit?

[Compare three recordings](write-capture.html) · [Reproduce the counterexample and width bounds](docs/WRITE_CAPTURE.md)

Allowing a single recorder flip as an alternative cause leaves only 13 of 258 late pairs uniquely identifiable with five bits. Parity separates recorder errors from delays. Rewiring the 16 accumulator taps into a byte locates all 258 pairs and all 64 singles on a synthetic odd-input tile. Two recorder flips can still mimic a pair. Run `make write-capture-check`.

![Unique pair diagnoses for three recorder designs](examples/write_capture.svg)

## One late accumulator write or two?

[Replay the collision](local-write.html) · [Check the four-bit lower bound](docs/LOCAL_WRITE.md)

All 16 final sums agree, yet a write arrived one clock late. In a synthetic 4 × 4 C++ self-test, even the best four-bit XOR wiring that locates every single delay leaves 144 of 258 simultaneous pairs looking like singles. Five bits separate all pairs from singles and locate all 64 single delays. Only 15 pairs have a unique location. Run `make local-write-check` to reproduce the experiment with odd operands and a trusted schedule.

## Can the right answer arrive on the wrong clock?

[Explore the timing fault](advance.html) · [Reproduce the experiment and proof](docs/ADVANCE.md)

A one-clock delay leaves all 16 final sums correct. On a 4 × 4 self-test, changing one input byte lets the XOR of three accumulator low bits uniquely identify 1,001 of 1,001 advance schedules, up from 210. This assumes a shared enable and a known input pattern. Run `make advance-check` to replay the synthetic C++ captures.

![Expected and delayed timing traces for two input patterns](examples/advance.svg)

## When does a two-bit marker fail?

[Replay a three-row loss](sample-gap.html#burst) · [Inspect the counterexample and lower bound](docs/BURST_CAPTURE.md)

Three consecutive losses can make two different source edges look identical. In a synthetic 128-clock read trace, 24 side-channel counts resolve all 1,014 ambiguous histories among 15,750 injections. The schedule depends on the reference and assumes reliable counts. Run `make burst-capture-check` to compare it with periodic sampling.

## Can a recorder hide a lost clock?

[Try the offline demo](sample-gap.html) · [See the proof and reproduce the sweep](docs/SAMPLE_GAP.md)

Drop one sample and repeat another during a stalled read. Even the accepted transfers can look perfect. In a synthetic 128-clock trace, a one-bit toggle flagged every edit but left 1,406 pairs ambiguous. A two-bit Gray marker located both positions for all 16,256 pairs. Run `make sample-gap-check` to compare the C++ probe against the independent ledger and replay the edits.

## When is one ready bit as useful as the entire history?

[Switch between two launch decisions](sample38.html). At a joint deadline of 149, observing edge 38 cuts worst peer turnaround from 54 to 52 clocks. [See why no other single sample helps](docs/SAMPLE38.md) or run `make sample38-check`.

## What if the delayed pulse can be anywhere?

[Try to beat 49 clocks](onset.html). One unpredictable delay can break the edge-41 policy below. At a joint deadline of 150, a controller using only arrival matches the [lower bound for controllers watching every past ready bit](docs/UNKNOWN_SLIP.md). Run `make unknown-slip-check` for the witness replays or `make unknown-slip-sweep` to regenerate and compare the search results.

## What if a ready interval stretches by one clock?

[Try the two conflicting launches](phase-slip.html). At arrival 34, meeting a 49-clock peer budget requires deciding at 38 or 39, but the first distinguishing signal arrives at 43. With a joint limit of 148, a [causal controller](docs/PHASE_SLIP.md) achieves the tight 50-clock bound. Run `make phase-slip-check`.

## Can one ready sample meet both deadlines?

At a joint limit of 145 clocks, [sample trace ready at edge 40](phase-admission.html) to cut worst peer turnaround from 66 to 64 clocks. The peer budget is 65. Only arrivals 40 and 41 need a different decision. [Replay the conflicting choices](docs/PHASE_ADMISSION.md) with `make phase-admission-check`.

## Does splitting a stall change completion time?

[Move three blocked clocks between eight replies](trace-reader.html#splitStall). With the same read latencies and resets, one of 64 placements takes 149 clocks and the rest take 144. The [deadline study](docs/SPLIT_STALL.md) explains why the worst case changes at three starts while the best overall guarantee holds. Run `make split-stall-check` to reproduce it.

## What if a register changes owners but keeps the old bits?

In a temporary C++ build, edge 15 accepts the right word but stores the wrong data for the next transfer. The [capture inspector](peer-audit.html#refillFault) catches the error 16 clocks before the first incorrect acceptance. Run `make peer-audit-check` to [compare the Python and browser checks](docs/STORAGE_AUDIT.md).

## Can a single output word free a read slot early?

[Compare two slots with and without an output register](trace-reader.html#outputBuffer). Under one pause of up to three clocks, the tightest joint deadline drops from 149 to 146 clocks while the peer budget stays at 65. Run `make output-buffer-check` to [replay the collision and verify the bounds](docs/OUTPUT_BUFFER.md).

## What happens when the receiver misses one handshake?

[Hold the sixth reply](trace-reader.html#sinkStall) to see why one clock of backpressure can cost five clocks of joint runtime. With variable latency and one possible stall, a new burst start table reduces arrivals with a possible deadline miss from 20 of 55 to zero. Worst peer turnaround rises from 50 to 56 model clocks. Run `make sink-stall-check` to [check the trade-off](docs/SINK_STALL.md).

## Can one slow read be worse than eight?

At arrival 47, uniform five- and six-clock reads both finish in 144 model clocks for the same reset history. Delaying only read seven takes 149. A revised [admission table](trace-reader.html#latencyJitter) meets both deadlines across all 55 arrivals and 256 delay patterns. Under uniform five-clock latency it costs three clocks of worst peer turnaround. Run `make latency-jitter-check` and [replay the collision](docs/LATENCY_JITTER.md).

## How much does a second outstanding read help?

[Compare two deadlines](trace-reader.html#dualDeadline) for a matrix workload and a competing eight-read burst. With a 147-clock joint limit, a second peer slot cuts worst turnaround from 71 to 43 model clocks at unchanged port bandwidth. One slot needs at least 149 joint clocks to guarantee 65-clock turnaround in the tested schedules. Run `make dual-deadline-check` to [reproduce the search and its counterexamples](docs/DUAL_DEADLINE.md).

## Can two clients share the port and meet a deadline?

[Move an eight-read burst](trace-reader.html#sharedDeadline) across 55 arrival edges. Round robin alone reaches 150 clocks in the worst case. Deferring the burst by up to ten clocks brings that down to 147, while the longest peer turnaround rises from 65 to 71. Run `make shared-deadline-check` to [replay the collision and inspect the tradeoff](docs/SHARED_DEADLINE.md).

## Can the same bandwidth meet a tighter deadline?

[Choose a port schedule](trace-reader.html#serviceSearch) before the sink phase is known. At two read IDs with head retention, spacing two returns evenly reduces worst completion from 152 to 145 clocks across five phases and up to two reader resets. A third reset can push it to 170. Run `make service-search-check` to [compare 72 designs and replay the boundary case](docs/SERVICE_SEARCH.md).

## How long should a reset test run?

[Explore 7,406 reset pairs](trace-reader.html#recoveryGrid) at fixed trace capacity. With three IDs and head retention, all 4,186 pairs through edge 91 meet a 147-clock deadline. Extending reset injection through trace delivery exposes ten misses. Run `make recovery-grid-check` to [compare nine recovery designs](docs/RECOVERY_GRID.md).

## When does a larger trace ring finish later?

[Move the reader reset](trace-reader.html#resetDepth) to edge 57. Going from two words to three removes four matrix stalls but cancels one extra read. Joint completion slips from 97 to 107 clocks. Run `make reset-depth-check` to [replay the counterexample and check 2,976 schedules](docs/RESET_DEPTH.md).

## Can a one-clock shift save a buffer word?

[Compare five sink phases](trace-reader.html#ringSize) with the same request bandwidth. Moving one grant from edge 32 to 31 reduces the required ring from four words to three. Run `make ring-size-check` for the [sizing rule and 360 depth comparisons](docs/RING_SIZE.md).

## When does a faster matrix stop saving time?

[Move the trace delay](trace-reader.html#bufferedRead) from 42 to 55. Read priority publishes the matrix 13 clocks earlier in both cases. At 55 the trace takes long enough to erase the entire lead at joint completion. Run `make buffered-read-check` to check [all 128 delays and the reset boundary](docs/BUFFERED_READ.md).

## What can a correct matrix hide?

Open [the reset replay](trace-reader.html#readState) locally and step from edge 60 to 61. A cancelled reply overwrites a register in a temporary fault-injection build. Both runs publish the same output. The [experiment](docs/READ_STATE.md) catches the overwrite in all 64 due-edge tests and explains how three reads can occupy 99 slot-clocks in 64 distinct clocks.

## Why does the same bandwidth give opposite results?

Open [the read wait comparison](trace-reader.html#reloadWait) locally after extracting the ZIP. With two replies per six clocks, a second retained pair costs six clocks under uneven spacing and saves six under even spacing in the opening example. Inspect each tag or [reproduce the comparison](docs/RELOAD_WAIT.md) across 15 masks, including a separate case where the preferred eviction order reverses.

## Can a free request slot save a read?

Open [the idle-slot comparison](trace-reader.html#spare) after extracting the ZIP. Select **Avoid two reads** to see a restart drop from 76 to 64 simulated clocks with the same 28 bytes of scratch. Select **Fewer reads, slower** to see why a larger output can take six extra clocks. The [experiment and replay commands](docs/SPARE.md) cover 891 synthetic cases, four schedules and the cost of tracking a second copy.

## When does waiting finish sooner?

[Compare 366 pairs of restart schedules](trace-reader.html#spillSource) after extracting the ZIP. Both policies use 28 bytes of scratch. In six cases, starting the new job earlier adds two external reads and increases completion time from 66 to 76 clocks. Follow the [same-edge handoff and source checks](docs/SPILL_SOURCE.md) or run `make spill-source-check`.

## Can a cancelled job return the right number?

Open [the replacement replay](trace-reader.html#generations) after extracting the ZIP. Move the replacement edge from 37 to 38. A temporary C++ fault now returns the old job’s 29. The correct answer is also 29. Across two schedules, final values missed all 22 equal-valued stale returns. Tracking the accepted write caught all 22. [See the plot, controls and limits](docs/GENERATIONS.md) or run `make generation-check`.

## Was the result wrong, or was the record lost?

Extract the ZIP and open [Output replay](trace-reader.html#cell). Select **Both faults** and use **First difference**. At full rate the first wrong sum appears at clock 89. With **Paced** selected, the missing descriptor appears at 113 before the wrong sum at 115. The same output changes from −81 to 687 in both runs. Switch injections independently to see why a complete diagnostic record cannot certify a matrix.

[Reproduce the signed-byte error and inspect the reference sums](docs/CELL_TRACE.md) with `make cell-check`.

![Output C[1,1] and descriptor checked independently on the same clock axis](examples/cell_trace.svg)

## How soon can the watchdog report a missing retry?

[Flip bits in the reset record](retry-hints.html) after extracting the ZIP. Two observations cut mean timeout delay from 60.09 to 32.36 clocks across 528 short-burst simulations. The worst case stayed at 65. Flip two bits to trigger a false alarm at 33 before a healthy offer at 41, then switch encoding to recover. [Compare four traffic profiles and reproduce the fault](docs/RETRY_HINTS.md) with `make hint-check`.

![Simulated time to detect silence after reset](examples/retry_hints.svg)

## Can a correct matrix hide an output error?

[Adjust the capture duration](reset-origin.html#visibility) in the extracted ZIP. With one response slot every eight clocks, 339 of 2,111 activated faults first appeared after matrix publication. A streaming watchdog can now tell an unfinished capture from a protocol failure. [Replay the 92-clock prefix and the alarm at clock 105](docs/VISIBILITY.md) with Python, or run `make visibility-check` to rebuild the comparison.

![Share of simulated sink faults still hidden at each cutoff](examples/visibility.svg)

## Can two passing reset tests fail together?

[Replay two resets](reset-origin.html) in the extracted ZIP. Combining individual reset failures misses 246 failing pairs and flags 246 passing ones under the default response schedule. Reusing clean byte histories predicts the first skipped offset clear across 8,372 cases under two response schedules. [Rebuild all 4,186 pairs](docs/RESET_ORIGIN.md) with `make reset-origin-check` and compare three ways to spend five capture slots.

![First skipped clear versus necessary reset history for three capture policies](examples/reset_origin.svg)

## What survives the first mismatch?

[Freeze the byte stream](sink-trigger.html) and change how five capture slots are used. A C++ checker compares every edge with an independent Python schedule. Across 192 synthetic runs with a visible fault, five rolling records preserve the reset in 128 cases. Four rolling records and one dedicated reset record preserve it in all 192, with gaps in the history. [Reproduce the experiment](docs/SINK_TRIGGER.md) with `make sink-trigger-check`.

![Simulated reset visibility with five capture slots](examples/sink_trigger.svg)

## How many extra wires would you record?

[Choose a set of sink probes](sink-probes.html) from the extracted ZIP. Across two synthetic workloads, four data wires catch all 122 byte-stream differences hidden from the port and reset log. Eight targeted inputs expose a blind spot in every four-wire choice. [Rebuild the three fault models](docs/SINK_PROBES.md) and check all 8,192 selections with `make sink-probes-check`.

![Four probes cover both initial workloads and miss four of the eight single-bit challenges.](examples/sink_probes.svg)

## Would a missing reset show up in the request log?

Open [the offline inspector](peer-audit.html) and select **Missing retry** to see why the reader owes a second request at edge 7. Then compare the two **Idle reset** examples. Across 96 single-reset positions in one synthetic workload, 59 changed the request history. Recording the reset bit exposed the other 37. [Reproduce the sweep](docs/ISSUE_PLAN.md) with `make peer-audit-check`.

![Reset visibility for each of 96 planned edges](examples/reset_visibility.svg)

## Can a wrong response pass an output check?

A temporary C++ build changes the read ID on a stalled port. The final matrix and every accepted consumer word and clock still agree. Open [the capture inspector](peer-audit.html) from the ZIP and replay edges 2 and 3. Only four of the 96 rows are needed to reproduce the first mismatch. [Rebuild both versions and check the CSV](docs/PEER_AUDIT.md) with `make peer-audit-check`.

![The offer changes from P1 to P0 before the closed port accepts it.](examples/peer_audit.svg)

## Which response goes first?

Open the [read timeline](peer-order.html) from the ZIP. Compare P0 and P3 at edge 66, then switch to the reset race. The same four data slots support three policies. Allowing replies to overtake can save 174 clocks in one case and cost 45 in another. [Reproduce the comparisons](docs/PEER_ORDER.md) with `make peer-order-check`.

![The first four requests, from grant through response and final acceptance](examples/peer_order.svg)

## How many reads should be in flight?

[Step through edge 150](peer-window.html) after extracting the ZIP. Giving the second reader four slots instead of one makes it finish 112 clocks earlier, yet the matrix takes 21 clocks longer. Switch the trace ring to two words and the system gains nine clocks. [Follow the holds and reproduce 930 paired runs](docs/PEER_WINDOW.md) with `make peer-window-check`.

![Matrix completion moves from 315 to 336 clocks when the peer grows from one slot to four.](examples/peer_window.svg)

## Can a faster reader make the system finish later?

Try the [two-client replay](two-clients.html) from the extracted ZIP. Step back from reset at 215, then move the reset to 214. A 42-clock loss disappears. [See the experiment and verification](docs/TWO_CLIENTS.md) or run `make two-clients-check`.

![The peer finishes 42 clocks earlier with round robin while the trace finishes 42 clocks later](examples/two_clients.svg)

## What happens when a memory grant moves by one clock?

A single shift in request timing turns a 14-clock saving into a 14-clock loss at the same bandwidth. [Explore all 120 comparisons](port-phase.html), [view the phase map](examples/port_phase.svg) or [follow the cancelled read](docs/PORT_PHASE.md). The matrix is ready at clock count 132 in both highlighted pairs.

## Does saving a reply always save time?

Keeping an out-of-order reply through reset cuts one trace from 306 to 252 clocks at the same two-slot capacity. Another trace takes 14 extra clocks with one fewer read. The matrix is ready after 132 clocks in all four runs. [Compare the timelines](examples/keep_slots.svg), [step through the cancellations](trace-reader.html#keep-slots) or [run the bounded checks](docs/KEEP_SLOTS.md).

## What if the receiver cannot roll back a byte?

A reset after three bytes can replay the entire first word. Keeping the registered head across a reader reset reduces 19 physical bytes to 16 in one capture. Three resets expose a 36-clock penalty in another. [Step through both streams](trace-reader.html#keep-head), [see the timeline](examples/keep_head.svg) or [replay the failure](docs/KEEP_HEAD.md).

## Can a slower trace link finish first?

Reducing the link from 32 to 8 bits makes the matrix wait one extra clock. With reset at edge 87 that delay avoids a retry and the full run ends 21 clocks earlier. The 8-bit link wins just once in 1,224 comparisons. [Move the reset by one clock](trace-reader.html#trace-link), [inspect the graph](examples/trace_link.svg) or [replay the accepted bytes](docs/TRACE_LINK.md).

## When is a second reply port worth adding?

In 12 synthetic cases, giving reads priority slowed the accelerator. Separating descriptor replies from memory completions turned all 12 losses into ties. With two resets, a pending write can absorb the entire setup lead. [Move the latency slider](trace-reader.html#descriptor-lane) or [reproduce the four-way comparison](docs/DESCRIPTOR_LANE.md).

**Can a single port close the gap?** Giving two setup words a turn recovers 42.6% of the extra port's aggregate clock savings across 640 matched inputs. It also slows 28 inputs. In one case the trace reader adds 18 held clocks while the producer saves nine. [Inspect the grants](trace-reader.html#reply-burst) or [replay the counterexample](docs/REPLY_BURST.md).

![One extra reply path saves up to 20 clocks, falling to zero when a store blocks address reuse](examples/descriptor_lane.svg)

## Can an earlier read make the result late?

Moving a read from clock 98 to 87 saves a later reload and cuts publication time from 113 clocks to 100. A reset in a different run reverses the benefit, from 107 to 112. [Compare the three outcomes](trace-reader.html#bounded-reply) or [reproduce the 940 matched cases](docs/BOUNDED_REPLY.md).

![The same arrival at 85 retires at 98 or 87 depending on priority](examples/bounded_reply.svg)

## Can two read credits match four shared credits?

A write acknowledgement needs a flag. A read needs a place for its data. With four request slots and a single reset, two read credits matched the four-credit trace in all 300 settings. A second reset breaks the match. [Step through the queue](trace-reader.html#split-reply), [see two replies waiting](examples/split_reply.svg) or [replay the counterexample](docs/SPLIT_REPLY.md).

## Can reusing a reply slot sooner make a matrix finish later?

Reserving response space prevents overflow in the three-slot example below. Reusing a credit on the retirement edge usually saves time, but one extra write before reset changes which requests get the slow delays. [Switch the delay assignment](trace-reader.html#spill-credits) to see a 32-clock loss turn into a one-clock gain. [Compare the policies](examples/spill_credits.svg) or [run the checks](docs/SPILL_CREDITS.md).

## How many memory replies can arrive while the array is stopped?

A cancelled job has four writes in flight. Its last reply overflows a three-entry buffer at clock 64, six clocks before the array can retire the first reply. [Change the buffer limit](trace-reader.html#ingress), [view the timing diagram](examples/spill_arrivals.svg) or [reproduce the 450 paired simulations](docs/SPILL_ARRIVALS.md).

## Can the same 64 bits of trace storage change matrix completion time?

A full trace buffer now stalls the live split-K engine. With 12-clock reads, one ring address and a waiting register take 121 clocks to publish the matrix. Two addressable words take 92. [Compare six layouts](trace-reader.html#coupled), [view the chart](examples/coupled.svg) or [reproduce a reset that makes extra buffering slower](docs/COUPLED.md).

**When can another read ID hurt?** With two trace words and two live response slots, a third ID cuts joint completion from 247 to 202 clocks in one reset sequence. A longer retry and a third reset reverse the result in another sequence, from 352 to 377 clocks. [Move the reader reset](trace-reader.html#trace-budget), [view the clock breakdown](examples/trace_budget.svg) or [replay both cases](docs/TRACE_BUDGET.md).

**Should retries leave an ID free?** With three IDs, limiting reads to the first undelivered record during cancellation avoids 59 discarded attempts across 192 inputs. Yet joint completion takes 509 more clocks in total. [Follow a useful read](trace-reader.html#recovery), [see the timing chart](examples/retry_guard.svg) or [compare three policies](docs/RETRY_GUARD.md).

**Which resets matter?** Removing any one of four resets hides a slowdown. Keeping only edge 67 reproduces it. [Toggle the resets](trace-reader.html#subsets), [compare all 16 subsets](examples/reset_subset.svg) or [minimize your own schedule](docs/RESET_SUBSET.md).

The shorter example hides a useful wait. [Isolate one decision](trace-reader.html#effects) to see how holding a request just before reset saves 14 clocks, even though the full retry policy loses seven. [See the graph](examples/retry_path.svg) or [replay the cutoff sweep](docs/RETRY_PATH.md).

## How long should the reader reserve an ID?

A seven-clock limit cuts the worst gap to the fastest of four policies from 131 to 21 clocks across 432 matched schedules with three IDs. Peak completion time stays at 504 clocks. On a separate stress set the worst gap stays at 173. [Compare the schedules](trace-reader.html#cooldown), [see the plot](examples/cooldown.svg) or [reproduce a five-clock loss](docs/COOLDOWN.md).

## Can a trace address be reused before a cancelled read returns?

One address can hold three successive jobs while the first read is still in flight. The safe reader delivers the final marker in 9 clocks and drains in 21. A separate failure returns the right bits from the wrong job. [Inspect the ring](trace-reader.html#ring), [see the timing diagram](examples/ring.svg) or [compare 2,832 matched cases](docs/RING.md).

## What happens when memory replies to a stalled reader?

A two-slot reader overflows at clock 22 if it forgets reads still in flight. Reserving space at issue preserves the trace and delivers the marker in 66 clocks versus 81 for serial reads. [Step through the failure](trace-reader.html), [compare the policies](examples/reader.svg) or [check why a late reply still owns a tag](docs/TRACE_READER.md).

## Will a trace FIFO keep up at exactly the average data rate?

With two slots, a bursty consumer drops two of eight raw records or stalls the source for four clocks. A packed record fits in one transfer and avoids both outcomes. [Change the service pattern](capture.html), [inspect the timing](examples/capture.svg) or [derive the buffer depth](docs/CAPTURE.md).

## What if the logger loses one record?

When job 5 disappears, the six-job scan detects 1,423 wiring faults but isolates only 725. A redesigned seven-job scan identifies all 1,457 modeled single faults after any one loss. It costs seven extra setup clocks. [Drop a record](lost-row.html), [compare the counts](examples/lost.svg) or [replay the C++ logger failure](docs/LOST_ROW.md).

## Can the right write carry the wrong value?

Reversing two lanes changes one pending word at clock 9. A reset hides the error before installation, and the final matrix still matches. [Replay the failure](docs/PAYLOAD.md) or [try a wiring fault offline](payload.html). Six carefully paired configurations identify all 1,457 modeled single faults in the recorded fields. [Sorting those same field values hides 51](examples/payload.svg).

## How many writes can a handshake monitor miss?

In a 34-clock experiment, both builds agree on every accepted response. One writes twice and the other writes twelve times. [Change the sampling rule](return-lane.html#receiver), [see the ten extra writes](examples/receiver.svg) or [replay the two-clock counterexample](docs/RECEIVER.md).

## Can a cancelled response change the next job?

Both runs publish [13, 16] at clock 23. At clock 4 only the faulty model writes the cancelled job’s configuration. One enable bit exposed the difference in all 604 paired runs with stale replies. [Follow tag 0](return-lane.html#shadow), [see the timeline](examples/shadow.svg) or [reproduce the fault](docs/SHADOW.md).

## Did both runs finish the same matrix?

Moving reset one clock later changes the winning job. For eight of 95 reset positions, comparing completion times would mix two different products. The checker also catches a bad partial sum in a cancelled job. [Move the reset](return-lane.html#handoff), [see the comparison](examples/handoff.svg) or [replay the failures](docs/HANDOFF.md).

## Can two different faults leave the same trace?

Two faulty builds agree on every ordinary trace field for all 197 clocks. A saved writer ID reveals the first wrong replacement, but both causes still fit. One bit at reset separates them. [Compare the captures](return-lane.html#diagnose), [view the three key clocks](examples/diagnose.svg) or [run the JSON checker](docs/DIAGNOSE.md).

## Should an eight-byte pair evict a four-byte word?

The same swap at clock 63 saves eight clocks in one multiply and costs twelve in another. A read guard separates these examples, but sometimes delays larger products. [Compare both decisions](return-lane.html#wide), [see the trace](examples/wide.svg) or [reproduce the sweep and a false speedup after reset](docs/WIDE.md).

## Does a skipped read change the next delay?

With alternating delays of 1 and 11 clocks, keeping the latest completed pair takes 61 clocks versus 72 for the first unused pair. Fixing delays to logical operations changes the comparison to 83 versus 72. [Inspect both traces](return-lane.html#order), [see the tail case](examples/tail_order.svg) or [reproduce 1,200 comparisons](docs/TAIL_ORDER.md).

## Can fewer reloads make a matrix multiply slower?

Marking writes already used by a merge reduces total reload traffic by 27.7% across 992 synthetic settings at a fixed 140-byte data budget. It costs ten control bits in this configuration. In 36 cases less traffic still takes longer. [Inspect each merge](return-lane.html#reuse), [see the timeline](examples/clean_pair.svg) or [reproduce the comparison](docs/CLEAN_PAIR.md).

## Should every transfer change priority?

Two fair round-robin rules compete on the same 140-byte matrix job. Changing the spill delay from 8 to 9 clocks reverses the winner. Updating priority on every transfer costs 30 clocks in the first case and saves 14 in the second. [Compare all 496 settings](return-lane.html#turns), [see the chart](examples/turns.svg) or [trace the reloads](docs/TURNS.md).

## Can a wrong bus grant leave the result and runtime unchanged?

Two simulated runs finish in 58 clocks with a dot product of −9. After reset the injected fault selects the wrong reply at clock 17, two clocks before the first wrong transfer. [Step through the replay](return-lane.html#release), [view the timeline](examples/lane-reset.svg) or [reproduce the 201 fault cases](docs/LANE_RESET.md).

## When can a slower read save four clocks?

A cancelled reload and a new request compete for one reply lane. Increasing the old delay from 20 to 21 clocks lets useful work go first. At 46 clocks the other layout wins. [Explore the reset boundary](duplex.html#boundary), [see the graph](examples/read-boundary.svg) or [derive the crossover](docs/READ_BOUNDARY.md).

## Can seven requests take longer than thirteen?

At a fixed 28-byte scratch budget, the controller can keep two partial sums or add a third queue slot. With alternating banks and a reset at 31, keeping the pair wins by 12 clocks at unit delay. A single slow read issued just before reset turns that lead into an 18-clock loss. [Explore the layouts offline](duplex.html#pairs) or [replay the counterexample](docs/PAIR_REPLAY.md).

## Did an extra write cost 63 clocks?

The second bank shifts a slow response onto a different request. Replaying the original delay for each job and operation turns **80 versus 143** into **80 versus 80**. A slow cancelled write can still delay publication. [Compare the four controls](examples/latency.svg), [vary response timing locally](duplex.html#latency) or [run the matched experiment](docs/JOB_LATENCY.md).

## Is a second memory bank worth 1 KiB?

Alternating spill addresses cuts recovery from **26 to 18 clocks** in one dot product. A second reset can reverse the advantage by moving the slow response onto the final read. [Compare the timelines](examples/banks.svg), [vary the delay locally](duplex.html#banks) or [replay the overwrite and inspect 4,352 comparisons](docs/SPILL_BANKS.md).

## Can one clock change the result?

Move a reset from clock 15 to 16 and the eager controller has already delivered **−16,256**. The delayed controller accepts the reset and delivers **16,129** for the next job. [See the two timelines](examples/commit.svg), [change consumer readiness locally](duplex.html#commit) or [reproduce the checks](docs/COMMIT_WINDOW.md).

## How many resets expose a slow read?

One timeout passes every sequence of up to seven resets in the tested window. At eight resets it takes **26 clocks instead of 21** to recover. [Inspect the two occupied tags](examples/bursts.svg), [scrub the replay locally](duplex.html#bursts) or [check the state search and its limits](docs/RESET_GRAPH.md).

## When should the second read wait?

Two policies both peak at 37 clocks. One exceeds a three-clock slowdown budget on **183 of 9,600** synthetic inputs. An offline check reduces that count to **zero** while saving 629 stale replies versus eager issue. [Filter the comparisons locally](duplex.html#guard) or [replay the failure outside the checked range](docs/ISSUE_GUARD.md#where-the-limit-breaks).

[View the results and method](docs/ISSUE_GUARD.md) · [Comparison chart](examples/guard.svg)

## Can a busy port delay recovery?

Round robin never wastes an open slot with demand, yet it recovers in **21 clocks** where two fixed schedules take **17 and 18**. An extra read before reset occupies the last free tag. [Compare all 5,120 synthetic cases](docs/SETUP_PORT.md) or [step through three examples locally](duplex.html#setup).

![Shared port replay showing both tags held across reset and stale replies at clocks 8 and 10](examples/setup.svg)

## Would a correct product catch a broken handshake?

Two C++ builds publish **−16,256 at clock 16**. One deliberately switches the tag on a stalled request. [Step through the replay](duplex.html) from the extracted ZIP or [read the experiment](docs/DUPLEX.md). Run `make duplex-check` to reproduce the fault in a temporary build and catch it at clock 6.

![Request tag must remain stable through the stall at clock 5 and acceptance at clock 6](examples/duplex.svg)

## Can a faster reply delay recovery?

An early reply frees a tag just in time for a read that the next reset cancels. The worst recovery takes **15 clocks** even though delaying each reply predicts **13**. [Inspect both traces](adversary.html) or [reproduce the search](docs/ADVERSARY.md) with `make adversary-check`. A greedy delay test underestimated the worst case in 148 of 1,280 synthetic scenarios with eager issue.

## Can a 28-clock deadline survive a phase shift?

A return grant every eight clocks can yield **28 or 32 recovery clocks**. Losing one grant pushes the same example to **36**. [Change the grants locally](forecast.html) or [derive the worst case](docs/FORECAST.md). Run `make forecast-check` to compare a fixed forecast against a controller that sees only past transfers and elapsed time.

## Should the second read start now?

[Replay a second reset](defer.html) locally to see why postponing one read saves **five clocks** with a single reset and costs **four clocks** when another reset follows. The [controller study](docs/DEFER.md) compares three issue policies, including a case that the 1,080-configuration grid missed. Run `make defer-check`.

With a return grant every clock, a second request tag cuts recovery from **19 to 15 clocks**. With a grant every eighth clock, it increases recovery from **28 to 36**. A cancelled read still consumes a return slot. [See the timing table](docs/TAGGED.md), open the [offline replay](tagged.html) locally or run `make tagged-check`.

![One versus two descriptor slots under periodic return grants](examples/tagged.svg)

## Can a later memory reply help?

The [shared response experiment](docs/FETCH.md) shows why a 17-clock deadline holds at write delays of 5 and 7 but fails at 6. A faulty controller returns the correct product one clock early by accepting two responses on one port. Run `make fetch-check` to reproduce the failure and [compare both scheduling policies](examples/fetch.svg).

## What do three setup clocks cost?

In the [descriptor timing lab](docs/DESCRIPTOR.md), two configuration reads and one activation push the first offer from clock 6 to 9. A periodic receiver then publishes at **16 instead of 8**. Shift its grant by one clock and both paths finish at 9. Open [descriptor.html](descriptor.html) from the ZIP to change the reset, read and receiver phases. Run `make descriptor-check` to verify the 64 pairs.

![Effect of configuration on the publication clock](examples/descriptor.svg)

## Can an empty queue miss a 20-clock deadline?

The same replacement job takes **13 or 76 clocks** with an empty queue at reset. The next memory delay depends on how many requests have already issued. [See the timing argument](docs/DEADLINE.md) and run `make deadline-check` to regenerate the comparison in memory. The new predictor budgets 14 and 77 clocks, down from 272 for both. This changes the estimate only.

![Recovery times and phase bounds across 14 reset clocks](examples/deadline.svg)

## Can a narrower write corrupt a matrix?

An 8-byte store is still in flight when a new job writes 4 bytes to the same address. A faulty controller publishes **8** four clocks before the correct result **10**. [Follow the counterexample](docs/RESHAPE.md) or extract the ZIP and open [reshape.html](reshape.html) to step through both traces. The reverse case shows exactly which word survives.

## Should a replacement job start immediately?

Overlapping new inputs with old writes cuts **136 clocks to 120** after one reset. With two more resets, it takes **192 clocks instead of 184**. [Trace the missed ready slot](docs/JOB_SWITCH.md) or [compare 103 reset schedules](examples/job_switch.svg). The C++ model stages each tile so a cancelled job cannot publish partial results.

## Why can two resets give a different answer?

A late store can overwrite a newer partial sum if a one-bit generation tag wraps. [Follow the two writes](docs/RESET_TRAIN.md) that change a signed dot product from **10 to 64** in a temporary faulty build. The controller keeps cancellation sticky until each pending request retires.

## Can a broken bus still finish on time?

[Replay a stalled response](return-lane.html) at clock 37. Removing the lock changes the bus owner while the final matrix and the 157-clock runtime stay identical. [Compare four return policies](docs/RETURN_LANE.md) and see how the order of acknowledgements changes partial-sum reuse.

## Can a faster store slow down the job?

A write that finishes one clock earlier can turn a local hit into an external reload. [Move the acknowledgement by one edge](posted.html) and see why the same multiply takes **55 or 43 clocks**. Retaining a completed pair in an idle slot removes the difference. On a larger synthetic case, three slots outperform sixteen under the same 256-byte data budget.

[Reproduce the timing boundary and compare four policies](docs/POSTED.md)

## Can reset make a multiply count a term twice?

A late store can overwrite a fresh partial sum. [Step through the fault](spill.html) that returns 96 instead of 75, then move reset through a second job. Waiting only at the next spill access saves up to **30 modeled clocks** across 249 reset positions with equal traffic.

[Reproduce the counterexample and compare restart policies](docs/SPILL.md)

## How many reads should be in flight?

With an eight-clock response delay, 11 slots cut a synthetic multiply from 1,232 clocks at eight slots to **1,049**. Reserving 32 slots displaces partial sums and raises the cost to 1,168. [Vary the queue and replay a reset](queue.html) or [see why ten simulations locate both minima among 3,824 designs](docs/PANEL_QUEUE.md).

## When is an input byte safe to overwrite?

A stalled mesh can still need an operand after its scheduled read time. [Replay two 11-clock executions](refill.html) that move the same bytes but return 31 and 35. Then compare five ways to load the next pass. At depth 101, refilling B first through a separate write port cuts **1,368 modeled clocks to 1,047** with the same 2 KiB budget and traffic.

[Reproduce the overwrite and the 1,152 runs](docs/REFILL.md)

## Why can four passes beat three?

The split-K executable extends a single tile to **4,096 terms** while keeping each mesh pass within 128. For an 8 × 384 by 384 × 8 multiply with 2 KiB of scratch, a fourth pass frees enough space to eliminate 1,024 bytes of intermediate transfers. The always-ready model drops from 1,450 to **1,368 clocks**. Add 256 bytes and three passes win again.

[Change the scratch budget offline](split-k.html) · [Reproduce the 736 cases](docs/SPLIT_K.md)

## Can 22 bits hold a sum of +2,097,152?

Yes, for up to 128 signed INT8 products starting at zero. One otherwise unreachable negative code represents the positive endpoint. Across 15 synthetic runs the compact C++ build matched the 32-bit trace at **256,850 PE samples**. A 16 × 16 array needs **5,632 instead of 8,192 logical accumulator bits**. The output bus stays unchanged.

[Explore the last addition offline](accumulator.html) · [Check the proof, counterexamples and tradeoffs](docs/ACCUMULATOR.md)

## Can a correct matrix hide a wrong register?

A temporary C++ fault changes 73 × 83 from 6059 to 6060 for one clock. The final matrix still passes. [Inspect the full and reduced traces](wave.html) offline or [import the synthetic VCD](docs/WAVE.md) to compare packed inputs and settled registers with the C++ probe and Python arithmetic. External HDL simulation remains open.

## Can you match the bus in four moves?

Choose when to return two credits instead of one. The [offline lab](grant-lab.html) shows the first clock where your read issues or receiver pins diverge. Across two synthetic captures, a direct C++ enumeration agreed with the search on **2,616,088 schedules**. Each capture has 54 minimum solutions. [Try a near miss and check the minimum](docs/GRANT_SEARCH.md).

## When does a replay really match?

Two double returns reproduce all 55 read issues in a reduced ID conflict. **VALID still differs at clocks 69 and 117.** Four carefully timed double returns reproduce all 176 receiver samples, even though the pending credit counts differ internally.

[Reproduce the search](docs/BURSTS.md) · [Inspect the mismatch offline](credit-sink.html#bursts) · [See the results](examples/burst_search.json)

## Can faster credit returns delay a result?

With two pending credits and one grant every four clocks, accepting two credits per grant cut total result clocks by **15.21%** across 3,072 matched simulations. A separate busy-ID case slipped from **195 to 196** clocks. Both versions became idle at 196. Step through the last read to see why.

[Read the experiment](docs/CREDIT_SINK.md) · [Replay ten pairs offline](credit-sink.html) · [See the comparison](examples/credit_sink.svg)

## When can the next read start?

An empty queue entry can still look busy to the issuer. Registering the return signal added **16.82%** to total simulated result clocks with one read entry and **0.48%** with two, across 768 matched inputs per depth. The model keeps the matrix result and the time to drain the port separate.

[Inspect credit returns](docs/RETURN_CREDITS.md) · [Compare traces offline](elastic.html#credits) · [View the chart](examples/return_credits.svg)

## Where should the second packet go?

Two read entries finished sooner than one read entry plus a response stage in 582 of 768 matched simulations. The stage won 17 and the rest tied. When the stage counted against the same outstanding limit, all 4,608 direct and capped trace pairs matched at the receiver.

Open [the offline viewer](elastic.html) and select **Queue wins** at clock 22 or **Stage wins** at clock 3. [Compare queue placement, tag priority and tail time](docs/CAPACITY.md).

![Effect of placing the extra slot before or after memory service](examples/capacity.svg)

## When can a response ID be reused?

Open [the response buffer viewer](elastic.html) from the extracted ZIP. At clock 5 memory hands off a packet. Reset cancels its job at 6. The receiver drops the original at 8. Starting the ID timer three clocks early makes a legal copy at 21 look late.

One 45-bit response slot cut total simulated result clocks by 3.008% with Lend at queue depth one. At depth four all 768 inputs tied. [Inspect the matched runs and the two-clock slowdown](docs/ELASTIC.md).

![Effect of one response slot by queue depth](examples/elastic.svg)

## Can a faster reply delay a result?

A reset can turn a two-clock saving into a two-clock penalty. Open [the offline reset explorer](lend.html) from the extracted ZIP and select **Reset penalty**. Step from clock 17 to see which read survives. [The arbitration study](docs/LEND.md) explains why reducing delayed second replies from 442 to 89 saved only 0.074% of total publication clocks across 44,640 synthetic runs.

![Effect of reset timing on replay arbitration](examples/lend.svg)

## Can the first copy beat a slow read?

[Compare two replay policies](docs/ROLLING.md) at a fixed 20-clock lifetime. Arming copies independently let both parity transports finish all 22,320 synthetic pairs, up from 14,101. In one collision, a copy occupied the response port and delayed the result by a clock. Extract the ZIP, open [the offline comparison](rolling.html) and step through clocks 17–19 in **Port collision**.

## Why would a longer reply lifetime slow the array?

A receiver must distinguish a delayed copy from a new response using the same ID. [Size the lifetime](docs/REPLAY_SIZE.md) with a C++ tool and check the boundary against a Python game. Rerunning both transports at a common lifetime chosen per pair admitted 7,807 of 8,219 previously excluded pairs. Another 412 exceeded the 64-clock limit. In one 32-read example, extending the lifetime from 21 to 64 [added 129 clocks](examples/replay_cost.svg) to each transport.

## Can an extra beat save three clocks?

[Change the READY pattern](read.html) while keeping each read's source delay fixed. Packed parity takes 17 beats to sideband's 16. With a continuously ready receiver it costs one extra clock. With READY repeating 1011 it finishes three clocks earlier. At clock 70, only one receiver can accept read 5. [Follow the replay and reproduce the controlled comparison](docs/READ_DELAY.md).

## When can three extra transfers finish earlier?

With a three-byte link, carrying parity in the packet takes 12 beats instead of 9. In one synthetic latency window this moves a read past a long delay, cutting publication time from 86 to 31 clocks. Moving the window two clocks earlier reverses the result. [Compare the two schedules](docs/PARITY.md) and [inspect the timing sweep](examples/parity.svg).

## Can two wrong reads still produce 14?

Changing [3, 4] to [4, 3] leaves the dot product with [2, 2] unchanged. [Explore the offline replay](source.html) to see which reads changed and how their errors cancel. In a separate [single-bit study](docs/SOURCE_BYTES.md), the checker located all 1,480 injected faults. The final matrix stayed correct in 472 runs.

## Can the receiver log hide a missing response?

Removing the first stalled offer can leave a plausible history. A [second trace taken before receiver classification](docs/INGRESS.md) catches all 52 single-event edits in a 46-clock example. The event-only stability check catches 26. Compare the [raw samples](examples/ingress_rejected.csv) with the [decoded prefix](examples/ingress_rejected.events) to see why the rejected clock appears in only one of them.

## What if only the middle clock is wrong?

A response carries −15, then −16, then −15. The first offer and the accepted byte agree in a comparison build. The normal receiver rejects the middle sample before transfer. [Open the response lab](holds.html) from the extracted ZIP or [reproduce all 512 signed-byte trials](docs/HOLDS.md).

## Can we shorten a failure without losing its cause?

[Search 14,040 schedules](docs/REPLY_REDUCTION.md) to cut a stale-byte replay from **415 to 177 records** while preserving the failing dot product. Move the multiplier and the 158-record example exposes a bad offer one clock before acceptance. [Compare the traces](examples/reply_lengths.svg) · [Replay the stalled transfer](examples/reply_flex_masked.json)

## Which request supplied a stale byte?

At edge 55 a temporary faulty C++ build accepts the wrong byte on a reused ID. With one multiplier set to zero, **all 15 outputs agree**. Set it to one and C[0,2] falls from **198 to 197**. [Reproduce both runs](docs/WITNESS.md) · [Follow the request](examples/cancelled.svg) · [Inspect the saved failure](examples/cancelled.json)

## Can a correct product hide a bad response?

Yes. Flipping one bit in a cancelled response leaves the final matrix intact. A clock-by-clock comparison catches the error. [Download the ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [operands.html](operands.html). Jump to edge 58 to see an obsolete packet leave as a new read takes its slot. Select any output cell to inspect its signed partial sums.

[Run your own matrices](docs/OPERANDS.md) · [Try three input pairs](examples/operands.json) · [Check all 65,536 signed byte pairs per layout](examples/signed_sweep.py)

## Why do all four bank layouts collide at K = 17?

A 5 × 17 times 17 × 5 multiply needs 510 operand bytes. Rotating selected words of A cuts the packet count from **257 to 161** and publication time from **642 to 404 simulated clocks**. A one-entry queue exposes a 24-clock regression on a smaller case. [Replay both comparisons](docs/SHAPE.md) · [Compare reduction lengths](examples/shape.svg)

## What does a registered grant cost?

With a two-entry queue at four bytes per clock, choosing the next read on the current packet's last beat saved **9.47%** of total clocks versus waiting for an idle link. It still took **4.49%** more clocks than same-edge selection on 962 matched simulations. [Reproduce a 15-clock regression](docs/REGISTERED.md) · [See how reset fills the queue](examples/registered.svg)

## Can a ready packet pass a cancelled read?

At four bytes per clock and two entries, serving the oldest ready read cut one simulation from **142 to 121 clocks**. Across 903 matched cases the worst live request age fell from 31 to 5 clocks. A narrower configuration shows a five-clock regression. Extract the ZIP and open [the clock inspector](oldest.html), or [compare both cases and the waiting bound](docs/OLDEST.md).

## Can a wider memory link finish later?

Doubling the payload width from two to four bytes per clock cut total publication clocks by **6.64%** over 891 matched simulations with a two-entry FIFO. In one case a cancelled read blocked the queue and the wider link took 142 clocks instead of 120. [Replay the two runs](docs/QUEUE.md) · [Move the slow window](examples/queue.svg)

## How can an earlier read cost ten clocks?

Open [Collection timing](collection.html) from the extracted ZIP and choose **Equal reads · 10 clocks lost**. A 2 × 2 mesh issues the same number of reads before reset under both policies. One read crosses a latency boundary and delays the next job. Compare all 35 packet collection times across four tiles. [Walkthrough and full results](docs/COLLECTION.md)

## Can two more reply IDs help after reset?

With the same Greedy scheduler, increasing the legal reply IDs from eight to ten cut total clocks to publication by **4.30%** across 3,046 additional synthetic jobs. A development case still took one clock longer because reset cancelled a newly issued read. The ten-ID layout needs the same sequence field width as sixteen IDs. [Replay the counterexample](docs/REUSE.md) · [Compare ID budgets](examples/reuse.svg)

## Can sharing a memory port cost ten clocks?

Open [Return port replay](share.html) from the extracted ZIP. Step from clock 13 to reset at 16 to see two newly issued reads get cancelled. Serving originals when both copy deadlines were safe reduced total clocks to publication by **4.55%** against exclusive reservation across 7,028 matched simulations. It also slowed 719 jobs. [Grant rule and limits](docs/SHARE.md) · [Paired results](examples/share.csv)

## Can a sender choose before READY?

Two replies share one port. At a gap of four clocks B must go first. At five neither order is safe. At six A must go first. [See the assumptions and proof](docs/GUARANTEE.md). The C++ rule matched an independent game on **55,440 contracts**. On 7,028 matched simulations, choosing the earlier release when both orders were safe cut total publication clocks by 3.38% but slowed seven jobs.

![First-offer deadline slack by transfer gap](examples/guarantee.svg)

## When must a ready packet wait?

Open [the two-reply map](pair.html) from the extracted ZIP. Move reset from clock 14 to 13 and inspect which first offers are legal. Of 50,220 synthetic inputs, 20,992 had no legal order after the first two transfers. On 688 others, serving the earlier release first would miss a deadline. [How the selector works](docs/PAIR.md) · [Results](examples/pair.csv)

## Can an old reply and a new read share an ID?

Open [the reply ID replay](pool_guard.html) locally. At clock 15 a duplicate stalls while a fresh read gets the same ID. Step to clocks 18 and 23 to see which data survives. Adding a second sequence bit cut total publication clocks by 5.96% in the four-slot, one-copy panel, yet delayed five of 8,370 inputs. [Contract and failure case](docs/POOL_GUARD.md) · [Paired results](examples/pool_guard_pairs.csv)

## Can four reply slots do the work of six?

Open [the allocation replay](allocation.html) locally. Move a reset by one clock to see why a four-slot pool takes **32 or 107 clocks** to publish the same dot product. Four slots matched six on all 8,370 original inputs, then fell behind on 434 inputs when a second slow window was added. [Design and limits](docs/ALLOCATION.md) · [Paired comparisons](examples/allocation_pairs.csv)

## Can more read slots slow down a job?

A second memory tag slowed **1,059 of 8,370** synthetic inputs. A third tag cut aggregate time to publication by 28.0% relative to one tag, but time through the final stale reply fell only 7.8%. [Replay both counterexamples](docs/WATCH.md) · [Compare timelines](examples/watch.svg) · [Paired results](examples/watch_comparison.csv)

## Can one bit tell us when to pause?

Open [Return bus lab](live.html) locally. Toggle any of five events and see two jobs that transmit the same bits but require different scheduling decisions. All 32 fixed one-bit mappings have a counterexample. A two-bit listener recovers the full observer’s final decision across **185,170 simulated runs** without logging a trace. [Design, fault injection and limits](docs/LIVE.md) · [Witness pairs](examples/live_width.csv)

## Can a faster average hide a slowdown on most inputs?

The [observation budget study](docs/EPOCH.md) follows 16 useful jobs through two stall patterns. With a one-clock charge per observation and a cap of two, independent receiver words save **0.895 clocks per interval on average** while **89.1% of intervals slow down**. The controller defaults to immediate issue. [Budget graph](examples/epoch.svg) · [C++ replay results](examples/epoch_direct.csv)

## How much is a late reply worth?

Open [Read the last replies](filter.html) locally and step past the final request. Three possible latency patterns collapse to one. Across 110,592 simulated pairs with stable timing, observing the remaining replies increased the number of faster pairs from **652 to 3,224** with no slowdowns. A separate weighted analysis over all 24-bit receiver words finds only **0.19%** total savings including training. [Method and break-even cost](docs/FILTER.md) · [Counts by pattern](examples/filter_cost.csv)

## Can a previous job tell us when to wait?

Open [Learning from stalled reads](history.html) locally. Toggle READY to hide a reply, then try **Stale history** and **Invalidate**. With the same memory phase across two jobs, two VALID samples improved **2,368 of 12,288** second jobs. Monitoring transfers plus READY improved 1,184. Both rules can lose time if the phase changes silently. [Design and limitations](docs/HISTORY.md) · [Paired results](examples/history.csv)

## Can waiting one clock cost seventeen?

Open [Startup bounds](pause.html) locally. Two read schedules each take at most 43 cycles in phase 241. On one shared READY word, they take **19 and 36 cycles**. Compare their transfers, change the stall limit or isolate a single dropped READY bit. The [paired search](docs/PAUSE.md) and direct C++ enumeration agree on the joint cycle counts for all **100,663,296** phase and receiver word pairs. [Bound table](examples/pause.csv) · [Timing information needed](examples/pause_screen.csv)

## When should the controller stay off?

Open [Deployment test](deployment.html) locally. Across 1,920 synthetic cases, screening the five-clock policy cuts the number of jobs slower than immediate issue from **82 to 13**. It bypasses 95% of families. Only four of the 43 cycles saved come from the decision bits. Select **Smallest +5 case** to reproduce a loss caused by a shifted flight pattern and a receiver stall. [Methods and limits](docs/DEPLOYMENT.md) · [Test rows](examples/deployment_test.csv)

## Does a policy survive a change in memory timing?

Open [Five decisions](issue_window.html) locally and select **9-cycle loss**. One 32-bit word controls five clocks of issue decisions. Training with the read delay included saves 99 cycles across 384 matched jobs. Shifting the memory pattern by one sample costs **100 extra cycles** across the same families, relative to immediate issue. Follow request 2 to see why. [Search and timing model](docs/ISSUE_WINDOW.md) · [All 864 cases](examples/issue_window.csv)

## Can an earlier launch finish later?

Open [Policy port](port.html) locally and select **Show reversal**. A single synchronous 32-bit port makes policy reads compete for time. Prefetch moves the last launch from clock 22 to 21, but its flight grows from one clock to four. The job takes **28 cycles instead of 26**. Across 4,320 paired simulations, prefetch beats demand reads in 1,263 cases and loses in 448. Immediate issue still wins on total cycles. [Reproduce the comparison](docs/PORT.md) · [All settings](examples/port.csv)

## When does a shortcut cost more?

Open [Table reads](directory.html) locally and step through an issue decision. Across 4,320 simulated jobs, a state directory cuts modeled 32-bit word touches from **417,998 to 88,660**. In family 26 a five-bit row straddles a word boundary and indexing costs more. [Inspect the addressing model](docs/DIRECTORY.md) or compare [1,080 policy settings](examples/directory.csv). The counts measure lookup traffic only.

## Do fewer controller states save bytes?

Open [the policy budget explorer](rom.html) from the extracted ZIP and change the limit from 28 to 29 bytes. For family 15 with five future READY bits, sharing suffixes cuts 22 states to 18 but expands the table from **44 to 54 bytes**. Pruning paths that never wait takes only **29 bytes**. [See the bit layout and fallback counterexample](docs/POLICY_ROM.md) or compare [all 1,080 settings](examples/policy_rom.csv). The sizes describe serialized software tables.

## How early must a stall be visible?

Open [Advance notice](preview.html) from the extracted ZIP. In family 15, move the slider from **4 to 5**. The controller can now see the stall at clock 8 and choose whether to issue at clock 3. Its worst gap to the offline optimum falls from two clocks to zero. In 61 of [120 synthetic families](examples/preview.csv), a gap remains even with every future READY bit visible. [Follow the search and C++ replay](docs/PREVIEW.md).

## Is another memory sample worth a wait?

Open [the refresh explorer](refresh.html) from the extracted ZIP and adjust the wait budget. Sampling the other launch phase cuts case 445 from **109 to 95 clocks**. With repeated phase changes, case 988 slows from **103 to 118**. The [experiment guide](docs/REFRESH.md) explains why faster feedback can hurt completion across [1,296 synthetic jobs](examples/refresh.csv). Replay [469 individual waits](examples/interventions.csv) with the C++ model.

## Where did the 24 extra clocks go?

Open [the decision explorer](regret.html) in the extracted ZIP. In case 445 the first wait costs just **two clocks**. Select **Next loss** to find another two at clock 25 and twenty more across ten later launches. Each step shows two complete schedules that you can replay. Try expiring old estimates in cases 470 and 492. One job saves 10 clocks and the other loses 40. See [how to reproduce the search](docs/REGRET.md) and [984 synthetic comparisons](examples/regret.csv).

## Would you issue at clock 23?

[Choose a launch in the extracted project](range.html). Two jobs present identical evidence. Waiting wins two clocks in one and loses two in the other, even with an optimal schedule afterward. A C++ interval predictor recovers a **116 to 87 clock** improvement in case 444 but slows case 445 from **93 to 109** compared with rejecting ambiguous samples. See the [timing argument and storage estimate](docs/RANGE.md) and [936 synthetic comparisons](examples/range.csv).

## Can the receiver tell how long a read took?

Open [the latency experiment](offer.html) from the extracted ZIP. Three memory delays leave exactly the same wire history. Move the first launch by one clock and **62 distinguishable histories become 64** in this synthetic test. Then inspect cases 404 and 444. Discarding ambiguous observations fixes one slowdown but costs 29 clocks in the other. The [experiment guide](docs/OFFER.md) explains the tradeoff and the [792 comparisons](examples/offer.csv) include a separate evaluation grid.

## Can past replies predict the next read?

[Compare the controllers](predict.html) in the extracted ZIP. A scheduler that learns only from completed transfers cuts one synthetic dot product from **147 to 107 clocks**. It also slows a constant-flight job from **36 to 39** when it mistakes receiver stalls for slow memory. Step through case 404 at clock 16 to see why. Across [504 cases](examples/predict.csv), this policy wins 240 and loses 60 against immediate issue. The [experiment guide](docs/PREDICT.md) covers state cost, changing latency, deliberate probes and the offline minimum.

## Can a later read finish sooner?

Open [issue replay](launch.html) from the extracted ZIP. Step from clock 23 to 24 to see how a one-clock wait lets a read arrive two clocks earlier. With the same signed inputs and two slots, a 32-term dot product takes **114 clocks with immediate issue and 84 with offline scheduling**. The search knows future delays. In [432 shorter comparisons](examples/launch.csv), 284 improve and 148 tie. See the [timing proof and replay commands](docs/LAUNCH.md) for the limits and the reset example.

## Which memory slot should issue next?

[Open the slot priority demo](rotation.html) in the extracted ZIP. Rotating priority across reset saves **four clocks** in one case and costs **seven** in another. The extra read issued before reset changes when the next job can reuse an address. Compare two policies against a [timing bound](docs/ROTATION.md) and find the smallest sequence width that keeps up with the port. [Inspect all 2,640 pairs](examples/rotation.csv).

## Does a shorter response wait deliver data earlier?

[Compare the same read across two policies](issue.html) after extracting the ZIP. A two-bit sequence counter gives a counterexample. Response wait falls from **one clock to zero**, yet the read finishes **two clocks later** because its address cannot be reused immediately. Across 104,838 matched reads in the synthetic sweep, 449 spend less time waiting for a response. None of those 449 finish earlier. [Follow three reads](docs/ISSUE.md) · [Compare sequence widths](examples/issue-width.csv) · [Inspect the three-bit cases](examples/issue.csv).

## Which read waits the longest?

[Open the latency demo](pace.html) in the extracted ZIP. With nine copies and resets at 21 and 24, one cancelled read waits until after the last copy. Pacing the grants cuts peak wait from **11 to 3 clocks**. Both runs take 76 clocks. Across 736 synthetic inputs, 273 peaks fall and 463 tie. [Separate avoided reads from shorter waits](docs/PACE.md) or [inspect the CSV](examples/pace.csv).

## Can a different grant save the deadline?

[Open the reset demo](reserve.html) in the extracted ZIP. Remove service at edge 26, then at both 26 and 30. In the first case the arbiter can still present the last copy at 31. In the second, every legal schedule fails. Across 828 synthetic inputs, reserving for two resets meets **621 of 621 feasible deadlines**, up from 466 for gap-based slack. A [shared-history test](tests/test_causal.py) checks how many original transfers can fit without advance notice of a reset. [See the cost in original reads](docs/RESERVE.md) or [inspect the timelines](examples/reserve.csv).

## Can a shorter wait leave runtime unchanged?

[Compare three return-port policies](burst.html) in the extracted ZIP. With nine extra copies of one packet, reserving time for the remaining copies cuts the longest original wait from **9 clocks to 4**. Both jobs take 62 clocks. Strict alternation misses the deadline by one clock. [Follow the decision and reset failure](docs/BURST.md) or [check 720 policy outcomes](examples/burst.csv).

## What does one extra reply cost?

[Open the shared-port demo](echo.html) after extracting the ZIP. At one transfer every 64 clocks, copying the first reply delays the result by 64 clocks. Copying the last leaves the result on time but keeps memory busy for another 62 clocks. [Replay the slot reuse at edge 19](docs/ECHO.md) or [inspect all 192 simulated runs](examples/echo.csv).

## Can delaying a read finish the job sooner?

[Open the slot comparison](guard.html) in the extracted ZIP and select **When waiting wins**. With alternating eight- and two-clock delays, waiting one clock before slot reuse cuts the simulated runtime from 149 to 116 clocks. With short fixed delays, adding two sequence bits instead removes a 45-clock penalty. [Follow the first three reads](docs/GUARD.md) or [compare 360 guarded runs](examples/guard.csv).

## Can a stale reply pass a slot check?

[Try all 28 substitutions](wire.html) in the extracted ZIP. The receiver rejects 18 and accepts 10. Nine change the result. In the tenth, swapping the signed operands leaves the product unchanged. [Reproduce the experiment](docs/WIRE.md) or [inspect the CSV](examples/wire.csv).

## Can the right answer hide a reset bug?

[Step through clock 14](series.html) in the extracted ZIP. After two resets, an old packet still owns tag 0. A [faulty build](docs/SERIES.md) reuses it early and still computes the correct matrix. The ownership check catches the error. Compare the output commit with the last memory reply across [252 configurations](examples/series.csv).

## How should a four-tile multiply spend 12 bytes on replies?

[Compare two equal-capacity designs](credits.html) after extracting the ZIP. Spending both slots on reads within one job wins 49 of 64 reset timings. Reserving one for an old reply wins the other 15. [Replay the reversal](docs/CREDITS.md) or check the [four-policy sweep](examples/credits.csv). The comparison counts packet payload only.

## When do four read slots lose to two?

[Open the reorder buffer](reorder.html) after extracting the ZIP and switch between two and four slots at clock 14. Four slots reduce mean latency from 22.75 to 19.43 clocks across [896 matched inputs](examples/reorder.csv), yet lose in 28 cases. [Follow the three-clock slowdown](docs/REORDER.md) or reproduce a tag reuse bug that changes −62 into 1.

## Can an earlier restart finish later?

[Move the reset clock](return-path.html) after extracting the ZIP. At clock 128, tagged restart issues 18 clocks earlier and finishes 150 clocks later. At clock 568 it saves 150 clocks. [Trace the shared return port](docs/RETURN_PATH.md) and [compare all 646 pairs](examples/return-path.csv) across four tiles. Tagged doubles the modeled packet payload capacity from 6 to 12 bytes.

## Could a late memory reply change 35 into 6?

[Replay the return path](late.html) from the extracted ZIP. Two resets can bring a one-bit tag back to zero while the original request is still live. [Reproduce the faulty build](docs/LATE.md) and see why waiting for tag reuse matters. Across [960 simulated inputs](examples/late.csv), two-bit tags beat draining 429 times and lose 156 times.

## Can reset discard a complete result?

[Move reset across the commit edge](bank-reset.html) after extracting the ZIP. Reset at clock 113 discards all 80 output bytes. One clock later the original result is already visible. [Reproduce the experiment](docs/BANK_RESET.md) across both issue policies and [inspect all 245 selections](examples/bank-reset.csv).

## Can saving nine stalls cost three clocks?

[Replay both schedules](responses.html) from the extracted ZIP. At clock 50, one design reads the next tile while the other waits to write its result. Overlapping bank requests with returning data cuts a larger job from 935 to 800 clocks, yet the smaller job takes 226 instead of 223. [Follow the missed read](docs/RESPONSES.md) or [inspect all 38 simulated runs](examples/responses.csv).

## Does the timing of four read opportunities matter?

[Toggle the eight read slots](words.html) in the extracted ZIP. With four open slots in a row, stopping at word boundaries saves 14 clocks. With alternating slots, a four-byte buffer wins by 12. [Reproduce the reversal](docs/WORDS.md) or [compare all 255 live masks](examples/words.csv). Both policies run the same signed matrix-vector multiply.

## What happens when all eight lanes read bank 7?

[Explore the bank grants](lanes.html) in the extracted ZIP. At step 7, toggle **Rotate A** and watch eight reads collapse into one clock. The 24 × 9 × 24 job falls from **2,136 to 1,633 simulated clocks** at the same 180 B input capacity. Rotating both operands brings back all 504 bank stalls. [Trace the addresses and the K = 16 reversal](docs/BANKING.md) or [inspect the 12 runs](examples/lanes.csv).

## Reuse a panel before the final multiply

[Step through the shared port](recycle.html) in an extracted copy. At clock 156 the first tile still has work to do, but its B input slot is free. Reusing it cuts the 8 × 8 job from **2,044 to 1,984 simulated clocks** at the same 276 B input budget. [Check the byte accounting and the 36 → 40 clock counterexample](docs/RECYCLE.md). This baseline assumes free address remapping.

[Give the slot one writer](docs/COPY.md) and [inspect explicit copies](recycle.html#copy). At 2 B/clock, scheduling the copy during output preserves the 60-clock gain. Copying first loses it. On a smaller job, doubling local copy bandwidth makes a held read delay the first store by two clocks.

## When do 36 cells beat 64?

[Move the input budget by one byte](scaling.html). With an always-ready two-byte port the 6 × 6 mesh wins by four clocks at 273 B. At 274 B the 8 × 8 mesh wins by four. [Follow the eight transfers that change the ranking](docs/SCALING.md) and compare throughput, cell use and traffic across two synthetic workloads.

![One more byte lets the 8 by 8 mesh hide eight more transfers](docs/crossover.svg)

## What if memory stalls?

[Size the input buffer](docs/ENVELOPE.md) for up to two read and two write stalls every 64 clocks. Three write patterns defeat the 8 × 8 mesh at 274 B. At 276 B it wins all 4,330,561 mask pairs for this job. In the [heatmap](gaps.html), compare the two **Writes only** presets.

[Shift write stalls by one clock](gaps.html). Select **Shift +2** and **Shift +3**. The 8 × 8 lead changes from two clocks ahead to one behind. [Trace the held bytes at clock 602](docs/SHIFTS.md) and see why two later loads also slow down.

[Explore the read calendar](gaps.html). Close two of every 64 read slots at a 273 B budget. The 8 × 8 mesh wins 2,011 of 2,016 paired runs and ties five. [Inspect the 2,018-clock tie](docs/HOLES.md) and move one slot to see a pending read delay the first store of a tile.

## Can you replay a failure from the input pins alone?

[Run the packed replay](docs/REPLAY.md) with a 12-clock synthetic recording. A clean mesh predicts **−22** from the captured bytes while the recorded sum is **−6**. Step through the first mismatch in a generated offline viewer. The C++17 driver needs only the array size and input pins. Python checks every register independently.

## Can two faults cancel before the first register?

[Compare four recordings](boundary.html) of the same multiply. A wrong prefetch and a register fault together preserve every post-edge register and every store. Capture the input before storage to narrow **four possible runs to one** in the zero-multiplier example. [Reproduce the experiment and see the trace cost](docs/TAP.md).

## Can a correct matrix hide a wrong sum?

[Follow a delayed read to PE (0,0)](divergence.html#retry). A temporary C++ mutation changes **6,059 to 6,060 for one clock**. Every store and the final matrix still match. Switch between the fault and control to see when each operand was accepted. [Reproduce the two-edge capture](docs/PINS.md) and compare packed inputs, stream registers and independent Python prefix sums.

## How much bandwidth does overlap need?

[Step through a grant conflict](arbitration.html). With two pending offers and a single byte path, write priority cuts deadline misses from **6,370 to 1,649 in 14,960 single-denial trials**. Two independent paths miss 1,496. Across the 880 clean starts and those trials, the single path matches split completion in 15,654 cases. In one counterexample a read loses 16 consecutive opportunities. [See the timing argument, costs and replays](docs/ARBITRATION.md).

## Can a write pass a stalled read?

[Replay the two channels](ports.html). At clock 334 a write succeeds while a read waits. The same input loss costs **488 clocks on one shared port and 478 on split channels**. Across 1,020 burst trials, separating reads and writes during retry cuts late completions from **677 to 425**. Even a shared controller told which byte will stall misses 633 within the tested wait and cap choices. The extra port doubles peak aggregate bandwidth. [Reproduce the comparison and inspect its limits](docs/PORTS.md).

## Can the controller hide a one-clock table read?

[Try the lookup timing lab](lookup.html). Read two candidate rows before reset, then choose by clock parity. Compared with a serial lookup, the paired model cuts late completions from **449 to 224 out of 3,190** at the cost of a wider read and 22 temporary data bits. Sharing the existing idle clock instead gives 319. The advantage depends on the pattern of read grants. Switch to the burst pattern to see it shrink or reverse on individual inputs.

[Timing contract and limitations](docs/LOOKUP.md) · [Joint optimization](examples/joint.py) · [Replay](examples/lookup.py)

## Can fewer early reads save a deadline?

[Compare prefetch limits](pressure.html). At the same 187 B payload reservation, limiting prefetch by tile cuts late runs from **372 to 267 of 3,190** with every previous pass preserved. A more aggressive table reaches 224 but loses five passes. Charge one clock for selection and even the best table with these waits misses 449. Follow the final store and publication slot in the offline replay.

[Results and limits](docs/PRESSURE.md) · [Search](examples/cap_search.py) · [Reproduce all disturbances](examples/pressure.py)

## Can a second sample recover a lost read decision?

[Move the sampling window](windows.html). Two starts have the same first six handshakes and the same reset time, yet need opposite retry decisions. Combining clocks 0–2 with 6–8 recovers all 13 decision-sensitive deadlines in the single-loss sweep. The original 16-entry table stays unchanged. **372 of 3,190 trials still miss**. Try the wrong period or charge an extra clock to see what breaks.

[Design and limits](docs/WINDOWS.md) · [Full replay](examples/replay_repeat.py) · [Viewer data](examples/windows.py)

## Can a single missed read break the deadline?

[Block one read](disturbance.html) in any of 3,190 synthetic trials. All 60 clean starts meet the 479-clock deadline. Suppressing one grant produces 385 misses. Replay the same disturbance with the original action pinned to separate service delay from a changed decision. Extending the read history from three to five bits recovers six deadlines without creating a new miss. Minimizing the miss count instead recovers nine but loses one previously successful case.

[Reproduce the collision](docs/DISTURBANCE.md) · [Inspect the sweep](examples/disturbance.py) · [Replay both policies](examples/replay_repairs.py)

## Can four observed bits recover a missed deadline?

[Edit the controller](feedback.html). With unknown port offsets, the best static plan misses a 479-clock deadline on 12 of 60 starts. The C++ controller samples three read handshakes and reset parity. It chooses whether to wait one clock and meets all 60 deadlines. Charging a separate clock for that decision removes the worst-case gain.

[Reproduce the experiment](docs/FEEDBACK.md) · [Inspect the policy search](feedback.py)

## Which port alignment breaks the deadline?

[Inspect the timing map](alignment.html). With a publication window every five clocks, shifting all three service masks together predicts a worst case of 473 clocks. Starting them independently exposes a **484-clock** run. A single layout sequence chosen across all 60 starts brings the worst case to **482**, including four setup clocks.

[Reproduce the missed window](docs/ALIGNMENT.md) · [Inspect the search](alignment.py)

## Can waiting one clock save six?

[Replay the retry at offset 4](blind.html). An immediate retry takes 473 clocks across all three jobs. Waiting one clock changes which reads overlap computation and brings the total to 467. Shift only the write mask and the same delay hurts.

[See the six offsets and the counterexample](docs/BLIND.md) · [Inspect the worst-case search](blind.py)

## Can a different memory split meet a 450-clock deadline?

[Compare two layouts](partition.html) on the same interrupted workload. With 264 B available, switching from three cache slots to two plus staging reduces elapsed time from **466 to 448 clocks** including setup. Try resetting both at the same clock to see why an apparent 310-clock run is misleading.

[Replay the experiment](docs/PARTITION.md) · [Read the exact search](partition.py)

## What survives a reset on the publication clock?

[Keep the previous result visible](retention.html) while an update fills a second bank. On clock 92, reset cancels all 48 pending bytes. One clock later, the update has already committed. Follow both outcomes and see why 87 live bytes can require 96 bytes of fixed storage.

[Reproduce the storage calculation](docs/RETENTION.md) · [Check the trace independently](verify/retention.py)

## Can the bus be right while the output is wrong?

[Look inside the output bank](bank.html) at the instant a reset interrupts a write. In 26 of 113 paired simulations a deliberately faulty build publishes a different matrix even though the port traces match. Follow address 5 from the old job to a new output four clocks before the error becomes visible.

[Run the byte audit](docs/BANK.md) · [Inspect the independent checker](verify/stores.py)

## Which byte survived reset?

[Move the reset clock](restart.html) to see why two failures at the same cell can have different causes. A 348-clock test shrinks to 45 clocks. A shorter 33-clock run pulls from the wrong row. The fault exists only in a temporary C++ build.

[Reproduce the experiment](docs/RESTART.md) · [Inspect the two-job reducer](verify/restart.py)

## Where did the byte change?

[Trace a packed input](packed.html) from a three-byte transfer to two neighbouring cells. Both injected faults produce −38 at the same register. One changes four outputs in the reduced case. The other leaves the entire matrix correct. Compare three replays to see how preserving the original operands and byte lanes shrinks a 334-clock failure to 68 clocks.

[Reproduce the comparison](docs/PACKED.md) · [Inspect the compiled experiment](examples/packed_study.py)

## Which wait breaks a cache hit?

[Move one wait](reduction.html) across five reads and sixteen writes. A temporary C++ variant forwards the wrong byte only when the third read stalls. The reducer cuts a 400-clock failure to 23 clocks while keeping a correct final matrix and the same bad register value.

[Replay the reduced case](docs/REDUCTION.md) · [Follow the accepted byte](verify/lineage.py) · [Inspect the reducer](verify/shrink.py)

## Can a stale cache byte pass a matrix test?

Open [the cache replay](cache.html) and select **First mismatch**. At clock 16 a deliberately faulty build forwards −7 instead of 9. Multiplication by zero hides the error. Switch one input to 1 and the last output changes from −6 to −22. The replay shows both builds side by side.

[Reproduce the fault](docs/CACHE.md) · [Inspect the checker](verify/residency.py) · [Compare cache occupancy](docs/CACHE.md#two-designs-with-84-bytes)

## Where should seven bytes go?

Open [the memory comparison](storage.html) from the extracted ZIP. Choose **No waits** and then **Reversal**. Changing the split between cache and staging reverses the winner. In a separate 84-byte example, staging costs 14 extra read bytes and saves 31 worst-case clocks.

[Replay both designs](docs/STORAGE.md) · [Explore memory tradeoffs](storage.py) · [Inspect all frontier points](examples/storage.csv)

## When does the fastest order miss a deadline?

Open [When the fastest order misses](orders.html) from the extracted ZIP. Switch the wait budget from **7 to 8**. The fastest order without stalls can now take 39 clocks. A different order guarantees 38 with the same 12 bytes of input traffic. Edit the six read delays to replay both paths. Choose **Use minimum** to see why four staging bytes suffice and three fail.

[Why the order changes](docs/MINIMAX.md) · [Find a robust order](minimax.py) · [Compare all 24 orders](examples/orders.csv) · [Size the buffer](sizing.py)

## Can the same 13 waits meet or miss a deadline?

Open [Where stalls land](waits.html) from the extracted ZIP. Switch **Spread** to **Concentrated**. The input, output and total wait count stay fixed. A read now crosses the end of computation and delays the first store. The job takes **29 clocks instead of 28**. Only three of the 1,084 legal placements with 13 waits miss this deadline.

[Derive the bound](docs/WAITS.md) · [Generate a worst case](bounds.py) · [Replay the input](examples/wait-13.txt) · [See every budget](examples/waits.csv)

## Which orders meet a 300-clock deadline at every start?

Open [Deadline lab](uncertainty.html) from the extracted ZIP and choose **300**. With a 12-byte staging buffer, 540 of 720 tile orders finish within 300 clocks at every possible starting offset. With 18 bytes, all 720 do. The fastest worst-case time stays at 294 clocks. The extra storage makes the choice of order less critical.

[Replay the missed store slot](docs/DEADLINES.md) · [Search under a deadline](robust.py) · [Results by offset](examples/uncertainty.csv)

## What changes in one clock?

Open [One clock apart](phase.html) from the extracted ZIP. Two runs reach tile 0 with identical cache contents after reading 20 bytes. Starting its first multiply at clock 48 favors tile 1 next. Starting at 49 favors tile 2. Jump to **+4** to see a pending read delay a store. Both endings produce the same matrix.

[Reproduce the experiment](docs/PHASE.md) · [Schedule a periodic port](phase.py) · [Compare search widths](examples/phase.csv)

## Can the right matrix hide a wrong multiplication?

Open [First divergence](divergence.html) from the extracted ZIP. At clock 2 the selected processing element should hold **−384**. A deliberately faulty C++ build treats −128 as 128 and produces **+384**. Step twice. A second sign error cancels the first. Every output is correct at the end of that tile.

The checker compares five register fields per processing element with an independent Python calculation. It catches the signed multiply, broken hold and incomplete reset at clocks **2, 3 and 10**. The original mesh matches all 126 samples. Select a different cell or switch between the four recordings to inspect the differences. All are software simulations.

[Run the comparator and import CSV](docs/EDGES.md) · [Input matrices](examples/edges.json) · [First failure prefix](examples/sign-prefix.json)

![Seven cache misses cost 161 input bytes in snake order and 126 in the optimal order.](examples/traffic.svg)

## When can a reader trust the output?

Open [Reset sweep](recovery.html) and move from clock 99 to 100. In the first case, reset cancels all 32 accepted bytes of a complete matrix just as its commit becomes ready. A different job starts and publishes its 12 bytes at clock 129. One clock later, reset misses the deadline and the first result stands. The difference is a separate handshake that makes a complete output visible.

[Reproduce the race](docs/RECOVERY.md) · [101 reset positions](examples/recovery.csv) · [Consumer protocol tests](tests/sink.cpp)

## When does reading ahead hurt?

Extract the ZIP and open [Port replay](handshake.html). Select **Next event** to follow a single byte from a blocked request to acceptance. The two runs use the same input, bus width and ready signals. The lower run can read ahead. The upper run waits for demand.

**One byte can cost three clocks.** In [the smallest example](examples/blocked.txt), one processing element multiplies −128 by 127 and then by −128. The input port accepts reads on clocks 0 and 1 of each six-clock period. The write sink is always ready. Both runs return [−16256, 16384].

| Clock | Demand only · 13 clocks | One byte of staging · 16 clocks |
| --- | --- | --- |
| 2 | Compute tile 0 | Compute tile 0 and offer the next B byte |
| 3–5 | Write the first three bytes of C | Hold the blocked B byte, 0x80 |
| 6 | Write the fourth byte | Accept the held read |
| 7 | Read B on demand | Start writing C |

The shared port cannot withdraw an offer. A blocked prefetch can therefore delay a ready store. Experiment 03 shows how a reset discards a split write, and 04 shows how it cancels a blocked read.

**A slow bus can still benefit.** On the 4 × 4 mesh below, a 2 B/clock port needs 16 clocks to read a 32-byte panel. Experiment 02 moves 28 bytes in 14 clocks and resumes at offset 28 after writeback. Five such prefixes save **70 of 388 clocks (18.0%)**. All three policies read 224 bytes and write 384 bytes. The count includes the full cold start and final store.

| Port | Staging budget | Holds per tile | Serial | Whole panel | Resume |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 B/clock | 32 B | 0 | 388 | 388 | 318 |
| 2 B/clock | 32 B | 3 | 406 | 326 | 326 |
| 8 B/clock | 31 B | 0 | 160 | 160 | 145 |
| 8 B/clock | 32 B | 0 | 160 | 140 | 140 |

These are simulated clocks on the synthetic 8 × 8 by 8 × 12 case, snake order, two cache slots, always ready. Serial uses zero staging. In the [180-case sweep](examples/resume.csv), resuming beat whole-panel admission in 138 cases, tied in 40 and lost in two. Both losses occur on 5 × 7 × 10, row order, 8 B/clock and 28 B of staging. Strict A-first issue can leave too little space for a complete B. The whole-panel policy can choose B first. The sweep samples two shapes and does not predict application speedups.

```sh
make
./build/arrayscope --resume 1 --size 1 --stage 1 --bandwidth 1 --read-ready 110000 --trace 1 < examples/blocked.txt
./build/arrayscope --resume 1 --stage 32 --bandwidth 2 --order snake < examples/8x8x12.txt
```

[Port contract](docs/MODEL.md#resumable-port) · [C++ controller](src/stream.hpp) · [Independent calendar and byte checks](tests/test_stream.py)

## Can a buffer save time without reducing traffic?

Extract the ZIP and open [Memory timing](overlap.html) offline. Scrub both schedules at the same clock. The green bursts are reads for the next tile. Click experiments 03 and 04 to see a scheduling rule backfire.

[![Two simulated timelines reading 224 bytes each. Lookahead finishes in 140 clocks versus 160.](docs/memory.png)](overlap.html)

Both runs use a 4 × 4 mesh, two panel slots, the same snake order and the same 8 × 8 by 8 × 12 matrices. The lookahead model adds the listed payload storage. The serial baseline has no staging. All pairs produce identical output and read 224 bytes.

| Port width | Extra bytes | Holds per tile | Serial clocks | Lookahead clocks |
| ---: | ---: | ---: | ---: | ---: |
| 8 B/clock | 32 | 0 | 160 | **140** |
| 8 B/clock | 31 | 0 | 160 | 160 |
| 2 B/clock | 32 | 0 | 388 | 388 |
| 2 B/clock | 32 | 3 | 406 | 326 |

With 32 bytes at 8 B/clock, five four-clock reads move off the critical path. This saves **12.5% of modeled cycles**. With 31 bytes, even one panel cannot fit.

**An admission artifact.** At 2 B/clock a read needs 16 clocks. A 14-clock window rejects it, while three holds expand that window to 17 clocks. The controller now hides 80 clocks at a cost of 18 holds, finishing 62 clocks earlier than the unstalled lookahead run. This apparent benefit depends on whole-panel admission and foreknowledge of pauses. With resumable reads, the same holds increase runtime from 318 to 326 clocks.

[192 timing comparisons](examples/overlap.csv) · [Port and buffer rules](docs/MODEL.md#optional-lookahead) · [Independent replay tests](tests/test_overlap.py)

## Try the counterexample

1. Extract the ZIP. Open [index.html](index.html) in a modern browser. No server or dependencies are needed for the viewer.
2. Choose **5 × 7 · 7 × 10** with **2 panels**, and compare **Snake** to **Optimal**. The sequence numbers in the output grid change. Click a tile to jump to its first multiply.
3. Select an active processing element (PE) and use the arrow keys to see the next product enter its running sum. Toggle **Inject stalls** and scrub through a stall. The sum holds while the clock advances.
4. Switch to **8 × 8 · 8 × 12**. Increase the cache from two to four panels and watch which fixed schedule wins.

The viewer replays 32 stored C++ traces over two input shapes, two capacities, two stall settings and four orders. The CLI accepts other matrices.

<details>
<summary>Preview the offline inspector</summary>

![ArrayScope inspector at cycle 13 with PE (1,1) selected](docs/inspector.png)

</details>

## Reproduce the experiment

Use a C++17 compiler with integer `from_chars`, Make, Python 3.10+ and Node.js 18+ for the viewer tests. All tests use standard libraries. Run from this directory.

```sh
make check
python3 planner.py 5 7 10 --cache 2
python3 planner.py 5 7 10 --cache 5 --stage 28
./build/arrayscope --order snake --stage 32 < examples/8x8x12.txt > build/memory.json
python3 -c 'import json; d=json.load(open("build/memory.json")); print(d["stats"]["cycles"],d["hidden"],d["peak_bytes"])'
./build/arrayscope --order snake < examples/5x7x10.txt
./build/arrayscope --path 3,0,2,1,4,5 --trace 1 < examples/5x7x10.txt > build/replay.json
python3 -c 'import json; print(json.load(open("build/replay.json"))["stats"])'
```

The memory command should print `140 20 32` for total clocks, hidden reads in clocks and peak staged bytes.

The CLI path uses zero-based **row-major tile IDs**. `planner.py` reports origins as output coordinates. `phase.py` reports tile IDs directly. The inspector labels tiles by **execution position**, starting at one. For example, the first tile of the optimized path has ID 3, origin (4, 0) and label 1.

## Serial results

Synthetic inputs, 4 × 4 mesh, 8 bytes per cycle, no stalls. Each entry gives **total modeled cycles / input bytes**. All orders return the same output for each input pair.

| M × K × N | Panel slots | Row | Snake | Column | Exact minimum |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 × 7 × 10 | 2 | 115 / 175 | 113 / 161 | 115 / 175 | **108 / 126** |
| 5 × 7 × 10 | 4 | 109 / 133 | 109 / 133 | 105 / 105 | **105 / 105** |
| 8 × 8 × 12 | 2 | 164 / 256 | 160 / 224 | 168 / 288 | **160 / 224** |
| 8 × 8 × 12 | 4 | 156 / 192 | 156 / 192 | 152 / 160 | **152 / 160** |

In the first row, a full panel holds 28 bytes. The last row panel holds 7 bytes and the last column panel holds 14. The planner chooses to reload these short panels. Both snake and optimal incur seven misses. The optimized path cuts input traffic by **21.7%** and load time from 23 to 18 cycles. Computation still takes 65 cycles and stores take 25, so the end-to-end reduction is **4.4%**.

For the full tiles, column order goes from last place to first among fixed schedules as the cache grows. With four slots both A panels survive while advancing through B. Input traffic reaches the 160-byte compulsory minimum. See the [216-run sweep](examples/sweep.csv) for additional shapes and bandwidths.

## What is checked

- [Buffer sizing tests](tests/test_envelope.py) replay all 27 minimum-lead witnesses. [Compare every timing value](docs/ENVELOPE.md#reproduce) with an independent absolute calendar.
- [Write shift tests](tests/test_shifts.py) check 48 packed traces and the [one-clock reversal](examples/reversal.csv). [Reproduce the full sweep](docs/SHIFTS.md#reproduce) for 516,096 compiled runs.
- [Read calendar tests](tests/test_holes.py) compare 55 full traces. The [sweep](examples/holes.csv) covers 76,997 cold starts. [Check every heatmap cell](docs/HOLES.md#reproduce-from-the-project-root) against the compiled stream.
- [Array sizing tests](tests/test_scaling.py) compare cache and staging choices against 639 brute-force cases. The [compiled sweep](examples/scale_study.py) checks 687 designs. The [design lab](scaling.html) exposes 780 workload, budget and bus selections.
- [Packed replay tests](tests/test_replay.py) exercise all signed byte pairs and 128-bit buses. The [mask sweep](examples/replay_masks.py) compares two decoders with forward enumeration. [Reproduce the results](docs/REPLAY.md).
- [Input tap tests](tests/test_tap.py) compare instrumented and uninstrumented models and reject invalid lanes. The [fault study](examples/tap_study.py) compares eight C++ recordings. [Viewer tests](tests/boundary.cjs) cover 24 evidence selections.
- [Retry replay tests](tests/test_pins.py) cover retained handoffs, interrupted tiles, packed input corruption and accepted lanes. The [paired sweep](examples/pin_sweep.py) checks 366,080 C++ PE samples across 1,760 runs. [Viewer checks](tests/divergence.cjs) follow 192 live operand pairs across both retry recordings.
- [Arbitration checks](tests/test_arbitration.py) distinguish contention from unavailable service and injected losses. The [browser audit](tests/arbitration.cjs) compares 47,520 schedules and a sample of individual edges with fresh C++ records when run with the [optional sweep](docs/ARBITRATION.md#reproduce).
- [Retry port tests](tests/test_ports.py) cover independent holds, post-store drain, invalid options, corrupted traces and the shared minimum. [Viewer checks](tests/ports.cjs) cover 3,400 matched selections. The [full port sweep](docs/PORTS.md#reproduce-the-comparison) is separate from the quick fixture checks.
- [Lookup tests](tests/test_lookup.py) cover row capture, the last legal setup clock, invalid configurations and joint optima. [Viewer checks](tests/lookup.cjs) cover 15,300 completions. Run the [optional replay and fixture check](docs/LOOKUP.md#reproduce) to regenerate these comparisons separately.
- [Prefetch tests](tests/test_pressure.py) check per-tile admission and trace integrity across 72 seeded configurations. The [viewer checks](tests/pressure.cjs) compare 2,040 retry pairs. The [calendar audit](examples/check_caps.py) covers 432 candidate vectors at two lookup costs.
- [Sampling tests](tests/test_windows.py) cover held-out read patterns, short demand, metadata mutations and capture boundaries. The [viewer checks](tests/windows.cjs) score 4,620 choices. Run [closed-loop validation](examples/replay_windows.py) for a C++ replay of each choice.
- [Lost read tests](tests/test_disturbance.py) cover the first and last read, held prefetch data, invalid targets, wider beats and identical observations requiring different actions. The [viewer checks](tests/disturbance.cjs) score all eight fitted tables. The optional full replay runs with `python3 -B examples/replay_repairs.py` after building.
- [Controller tests](tests/test_feedback.py) check event-driven cancellation, history-dependent decisions and the cost of an extra clock. The [editor test](tests/feedback.cjs) covers 4,096 binary tables.
- [Independent port tests](tests/test_alignment.py) compare 451,008 reset and finish times against C++. The [viewer checks](tests/alignment.cjs) cover 324 selections and 26 deadlines.
- [Unknown start tests](tests/test_blind.py) compare 7,776 C++ executions against Python predictions. The [viewer test](tests/blind.cjs) exercises 1,144 retry frames and 12 deadlines.
- [Partition tests](tests/test_partition.py) compare the planner with 1,064 full C++ layout combinations. The [viewer test](tests/partition.cjs) checks 200 settings and flags 46 unequal workloads.
- [Retention tests](tests/test_retention.py) sweep 61 reset positions and check signed mesh state on 96 seeded streams. The [viewer test](tests/retention.cjs) checks 414 occupancy frames.
- [Output bank tests](tests/test_stores.py) check the optional store records against signed products, detect publication drift and compare 72 pairs with and without instrumentation. The [viewer test](tests/bank.cjs) exercises 113 reset and width combinations.
- [Reset relocation tests](tests/test_restart.py) check all 49 boundary positions on the reduced pair, equal-payload decoys, signed endpoints and corrupted traces. The [viewer test](tests/restart.cjs) exercises all positions and five shortcuts.
- [Packed transfer tests](tests/test_packed.py) check 48 seeded configurations, coordinate identity and a reset during backpressure. The [viewer test](tests/packed.cjs) checks all nine combinations of build and reduction.
- [Lineage tests](tests/test_lineage.py) trace active operands, reset a job at every clock and reject damaged captures. The [compiled replay](examples/reduce_study.py) moves a single wait to every transfer of the reduced case. [Viewer checks](tests/reduction.cjs) cover 22 selections.
- [Resident data checks](tests/test_residency.py) replay 72 order and capacity pairs, 64 seeded jobs, resets across a replacement run and two 84-byte designs. A [temporary C++ mutation](examples/cache_study.py) and [viewer checks](tests/cache.cjs) show how one zero can mask a wrong operand.
- [Storage checks](tests/test_storage.py) compare complete frontiers. The [compiled experiment](examples/storage_study.py) covers 1,315,116 route and delay combinations. [Viewer checks](tests/storage.cjs) vary the deadline and wait budget.
- [Route selection](tests/test_minimax.py) and the [compiled sweep](examples/order_study.py) check 17,496 combinations of order and waits at 5 B plus 28,672 with evictions and write delays. The [capacity sweep](tests/test_sizing.py) includes the 5 B case and covers 157,464 runs across nine sizes. An eight-tile regression compares the search with all 40,320 orders. [Browser checks](tests/orders.cjs) cover every budget and deadline in the demo.
- [Bound checks](tests/test_bounds.py) compare exact worst cases with 31,137 delay vectors across three configurations. The [viewer](tests/waits.cjs) matches C++ on 389,120 clock samples for the single-PE job.
- [Grant search](tests/test_grant_search.py) checks small domains and prefix invariants. Run `make grant-search` for the stored examples and controls or `make grant-exhaustive` for the [unpruned C++ comparison](tests/grant_oracle.cpp).
- [Sparse grants](tests/test_bursts.py) distinguish matching publication times, issues and receiver pins. Run `make burst-search` to check the [bounded reduction](examples/reduce_bursts.py).
- [Return stalls](tests/test_credit_sink.py) cover grant phase, finite storage, consecutive resets and lost credits. Run `make credit-sink` to reproduce the [sweep](examples/credit_sink.py) and check the offline replay.
- [Credit returns](tests/test_return_credits.py) exercise reset crossings, duplicate releases, same-edge reservations and delayed quiescence. Run `make return-credits` to check the [matched sweep](examples/return_credits.py) and playback.
- [Capacity controls](tests/test_capacity.py) isolate admission and tag priority. Run `make capacity` to check the [matched grid](examples/capacity.py), chart and extended playback.
- [Response stage tests](tests/test_elastic.py) exercise reset retention, drain and replacement, signed bytes and ID lifetime. Run `make elastic` for the [matched sweep](examples/elastic.py) and [viewer checks](tests/elastic.cjs).
- [Lend tests](tests/test_lend.py) replay the reset reversal and the largest measured changes in simulated clocks. Run `make lend` for the [arbiter search](tests/lend.cpp), [matched panel](examples/lend_panel.py), lock audit and offline control checks.
- [Rolling replay tests](tests/test_rolling.py) exercise service bounds, packet locks and resets. Run `make rolling` for the [full comparison](examples/rolling_panel.py) and `node tests/rolling.cjs` to check the demo controls.
- [Replay sizing tests](tests/test_replay_size.py) check the minimum lifetime, unsupported schedules and ID reuse stalls. Run `make replay-size` for the [matched reruns](examples/replay_size.py).
- [Read delay tests](tests/test_read_delay.py) cover matched service, interrupted bank spills and malformed records. Run `make read-delay` for the [paired sweep](examples/read_panel.py) and `node tests/read.cjs` for the offline controls.
- [Link parity tests](tests/test_parity.py) cover scheduling, control flags and trace validation. Run `make parity` for the [fault and cost study](examples/parity_study.py) and use the [paired panel](examples/parity_panel.py) for broader timing checks.
- [Source tests](tests/test_source_bytes.py) check tile-specific operand reads and dot-product reconstruction. [Rebuild the captures](examples/source_study.py) and [test the replay controls](tests/source.cjs).
- [Port tests](tests/test_ingress.py) check dropped edges, control bits and rejection prefixes. [Reproduce the comparison](examples/ingress_study.py) and [check the shape panel](examples/ingress_sweep.py).
- [Hold tests](tests/test_hold.py) check stalled packets through reset and publication. [Compare temporary C++ builds](examples/hold_study.py), [audit complete captures](examples/hold_sweep.py) and [exercise the response lab](tests/holds.cjs).
- [Reduction tests](tests/test_reduce_reply.py) check cropped inputs, signed products, missing holds and changed transfers. [Rebuild the four captures](examples/reduce_reply.py) with `python3 -B examples/reduce_reply.py --check`.
- [Witness tests](tests/test_witness.py) cover lost records, damaged IDs and replay. [Audit lane origins](examples/origin_sweep.py) or [run the isolated fault](examples/reused_reply.py).
- [Explicit operand tests](tests/test_operands.py) cover signed limits, resets, stale data and malformed input. [Replay controls](tests/operands.cjs) check all 83 edges against fresh C++ runs. [Regenerate the demo](examples/operand_replay.py).
- [Variable shape tests](tests/test_shape.py) check clipped tiles, bank conflicts, reset boundaries and corrupt outputs. [Regenerate the bank comparison](examples/shape_study.py).
- [Grant timing tests](tests/test_registered.py) cover reset across a registered grant, stable replies and corrupted transfers. [Regenerate the timing comparison](examples/registered_study.py).
- [Service order tests](tests/test_oldest.py) check nonpreemption, reset and return age. [Regenerate the comparison](examples/oldest_study.py) and [check the offline controls](tests/oldest.cjs).
- [FIFO tests](tests/test_queue.py) check byte counts, backpressure and reset. [Regenerate the link comparison](examples/queue_study.py)
- [Mesh capture tests](tests/test_collection.py) check nine outputs, clipped tiles and interrupted jobs. [Viewer tests](tests/collection.cjs) exercise all 218 paired counterexamples. [Regenerate results](examples/collection_study.py)
- [ID reuse tests](tests/test_reuse.py) check interrupted jobs, placement and malformed inputs. [Wrap tests](tests/guard.cpp) exercise the expiry edge. [Generate the comparison](examples/reuse_study.py)
- [Port sharing tests](tests/test_share.py) compare [C++ grants](tests/share.cpp) with an [independent search](verify/share.py) and check packet stability across reset. [Replay checks](tests/share.cjs)
- [Service tests](tests/test_guarantee.py) compare [C++](tests/guarantee.cpp) with a [finite game](verify/guarantee.py) and replay budget violations and a slowdown. [Results](examples/guarantee.csv)
- [Two-source tests](tests/test_pair.py) check both service orders, impossible inputs and identical pasts requiring different actions. [Unit sweep](tests/pair.cpp) · [Map checks](tests/pair.cjs)
- [Guarded slot tests](tests/test_pool_guard.py) check wrap, reset, injected copies and stall reasons. [Receiver probes](tests/guard.cpp) reproduce late aliasing. [Viewer checks](tests/pool_guard.cjs) cover the paired replays.
- [Allocation tests](tests/test_allocation.py) compare four schedules on matched inputs, reject slot aliasing and reproduce cases where earlier issue hurts. The [replay test](tests/allocation.cjs) steps every example.
- [Tagged capture tests](tests/test_watch.py) check the [C++ driver](tests/watch.cpp) against an [independent Python calendar](verify/watch.py) across stalled replies, resets and post-publication traffic.
- [Live return tests](tests/test_live.py) compare the [listener](src/live_phase.hpp) against [independent histories](verify/live.py) and replay corrupted frames. The [lab test](tests/live.cjs) exercises all 32 one-bit mappings.
- [Interval tests](tests/test_epoch.py) compare the [three-state controller](src/phase_epoch.hpp) to full mask intersections, check all phase boundaries and enumerate short sequences against the [cost and risk model](verify/epoch.py).
- [Filter tests](tests/test_phase_filter.py) compare the [C++ observer](src/phase_filter.hpp) to independent queue partitions, check invalidation across every phase change and enumerate short word pairs. [Viewer tests](tests/filter.cjs) replay all 203 class transitions.
- [History tests](tests/test_history.py) check the [C++ gate](src/history_gate.hpp), ambiguous observations, lost continuity and phase aliases. [Viewer checks](tests/history.cjs) reproduce the six matched trial summaries.
- [Pause tests](tests/test_pause.py) compare paired states with direct [C++ stream enumeration](tests/pause.cpp). [Viewer checks](tests/pause.cjs) replay the bound controls and tables.
- [Deployment tests](tests/test_deployment.py) cover malformed tables, split overlap, repeated jobs and joint failures. [Viewer checks](tests/deployment.cjs) audit the summaries and all 16 combinations.
- [Issue window tests](tests/test_issue_window.py) cross-check two search algorithms and the nine-cycle loss. [Viewer checks](tests/issue_window.cjs) replay 192 request comparisons.
- [Port tests](tests/test_port.py) check live decisions, malformed images and a prefetch reversal. [Timeline checks](tests/port.cjs) exercise both controllers across 24 paired examples.
- [Directory tests](tests/test_directory.py) cover empty ranges, malformed images and wide keys. [Viewer tests](tests/directory.cjs) check 2,441 decision clocks.
- [Packed policy tests](tests/test_policy_rom.py) exercise state equivalence, invalid encodings, 512 waits and late fallback. [Budget checks](tests/rom.cjs) cover 6,339 boundaries.
- [Preview tests](tests/test_preview.py) check 540 optima by complete launch calendars, hidden information, invalid policies and replay limits. [Viewer tests](tests/preview.cjs) check 1,080 selections.
- [Refresh tests](tests/test_refresh.py) check budget limits, reset, causality and altered traces. [Viewer tests](tests/refresh.cjs) check 1,765 budget selections.
- [Prefix tests](tests/test_regret.py) compare both optimal continuations with independent grant calendars. [Decision viewer tests](tests/regret.cjs) check the displayed costs and wait lists.
- [Flight interval tests](tests/flight_range.cpp) enumerate 20,480 delay pairs. [Controller tests](tests/test_range.py) check resets and causality. [Viewer checks](tests/range.cjs) cover both choices and all seven replays.
- [Sampling tests](tests/test_offer.py) decode the controlled delay from wire events and check reset cancellation. [Viewer tests](tests/offer.cjs) verify both schedules and seven replay cases.
- [Prediction tests](tests/test_prediction.py) change future service patterns and check that earlier decisions stay fixed. [Viewer tests](tests/predict.cjs) check all displayed clocks.
- [Issue replay tests](tests/test_launch.py) compare a chronological bound and offline search with exhaustive short schedules. [Viewer checks](tests/launch.cjs) verify every selectable clock.
- [Slot priority tests](tests/test_rotation.py) enumerate six-read schedules and test same-edge refill after cancellation. [Viewer checks](tests/rotation.cjs) compare every bar and bound with the CSV.
- [Issue tests](tests/test_issue.py) check credit pressure, reset, sequence reuse and corrupted traces. The [timing viewer tests](tests/issue.cjs) check every segment of each preset.
- [Latency tests](tests/test_pace.py) check cancelled reads, refill, causal prefixes and drain. [Viewer tests](tests/pace.cjs) reproduce every peak interval.
- [Reset reservation tests](tests/test_reserve.py) check held transfers, causal decisions and final drain. [Enumerate interruptions](tests/reserve.cpp) and [check the viewer](tests/reserve.cjs) against all 828 inputs.
- [Burst arbitration tests](tests/test_burst.py) check deadlines, held grants, rejection and final drain. The [viewer regression](tests/burst.cjs) checks three policies on every input pair.
- [Shared-port tests](tests/test_echo.py) check held copies through reset and drain. A [receiver control](tests/echo.cpp) exposes the ready-only failure. The [viewer test](tests/echo.cjs) compares the interactive results with the CSV.
- [Reply identity](tests/test_wire.py) checks the [finite address](docs/WIRE.md) against the original model. [Guard tests](tests/test_guard.py) and [receiver probes](tests/guard.cpp) check bounded duplicates. The [comparison viewer](tests/guard.cjs) checks all timing rows.
- [Repeated replacement](tests/test_series.py) checks finite tag reuse, obsolete traffic and memory quiescence. The [fault test](tests/series_fault.py) catches an early issue with an unchanged final matrix. The [viewer checks](tests/series.cjs) cover 1,058 clocks on 12 timelines.
- [Two-credit tests](tests/test_credits.py) check physical reads, in-order collection and replacement at 160 reset positions per policy plus 96 seeded cases. The [viewer checks](tests/credits.cjs) compare eight captures with 3,165 simulated clocks.
- [Deadline checks](tests/test_robust.py) compare every one of the 57,600 demo combinations with C++ and with the browser table. [Viewer tests](tests/uncertainty.cjs) check all four buffer sizes at 30 deadlines and 20 offsets.
- [Phase checks](tests/test_phase.py) compare the resumable scheduler with 43,920 compiled C++ permutations and 48 randomized CLI replays. The [four-run viewer](tests/phase.cjs) covers all 54 offsets.
- Run `make deadline-sweep` for [7,776 two-bit service cases](examples/deadline.py) with timing, ownership and output checks.
- Run `make reshape-check` to [replay width conflicts](examples/reshape.py) and check the offline captures. Run [mixed-shape stress](examples/reshape_stress.py) to test the [recovery budget](verify/restart_bound.py).
- Run `make switch-check` to [replace signed operands](examples/job_switch.py), check [atomic publication](verify/publication.py) and reproduce the reset-priority fault.
- Run `make reset-check` to [replay two resets](examples/reset_train.py), verify the [response diagram](examples/reset_order.svg) and check [address ownership](verify/recovery_history.py) across cancelled attempts.
- Run `make lane-check` for [response arbitration](examples/return_lane.py), a [temporary C++ mutation](examples/lane_mutation.py) and the offline replay. [Protocol tests](tests/test_return_lane.py) also run with `make test`.
- Run `make posted-check` to audit [out-of-order spill responses](examples/posted_study.py), reset replays and the [interactive comparison](tests/posted.cjs). [Protocol tests](tests/test_posted.py) run with `make test`.
- Run `make spill-check` to rebuild the [late write fault](examples/spill_study.py), audit all 498 restarts and check the replay controls. [Spill port tests](tests/test_spill_port.py) run with `make test`.
- Run `make queue-check` to audit the [bounded search](examples/queue_design.py) by exhaustive simulation and check the offline explorer. [Delayed return tests](tests/test_panel_queue.py) run with `make test`.
- Run `make refill-check` to recompile the [fault example and sweep](examples/refill_study.py), audit all overlapping passes and exercise the [viewer](tests/refill.cjs). [Reset and port checks](tests/test_refill.py) run with `make test`.
- Run `make split-check` to compare [long reductions](src/split_k.cpp) with [direct prefix dots](verify/split_k.py) and exercise the [offline explorer](split-k.html). [Reset and boundary tests](tests/test_split_k.py) run in `make test`.
- Run `make accumulator-check` for the [22-bit range tests](tests/residue.cpp), [matched stream data](examples/accumulator.py) and [explorer controls](tests/accumulator.cjs). The [reset and depth cases](tests/test_residue.py) run with `make test`.
- [Waveform tests](tests/test_wave.py) challenge clock alignment, unknown values and signed lanes. Run `make wave-check` to regenerate the [offline comparison](wave.html) and exercise its controls.
- [Edge checks](tests/test_edges.py) verify the standalone probe across 128 seeded epochs and exercise ordered CSV import and failure reporting. [Viewer tests](tests/divergence.cjs) compare 504 cell selections. The example generator recompiles three independent C++ mutations and replays each failing prefix.
- [Register model](src/model.hpp) moves operands one link per tick. [Independent checks](tests/test_model.py) place each product directly at its expected cycle and compute prefix sums with Python integers. Cases include all 65,536 signed byte pairs, a 128³ workload, edge tiles, stalls, invalid input and 72 seeded randomized configurations.
- [Planner](planner.py) minimizes cycles, then bytes and finally the sequence of tile IDs. [Exhaustive tests](tests/test_planner.py) compare six configurations against all 720 permutations each using a separate timestamp-based cache. [Replay tests](tests/test_path.py) feed optimal paths back to C++ on 24 randomized cases and reject incomplete or duplicate paths.
- [Overlap tests](tests/test_overlap.py) compare the transfer log with a timestamp-based cache and a byte-service oracle over 80 seeded cases, exact admission boundaries and five exhaustive searches of 720 paths each. [Timing viewer tests](tests/bus.cjs) check all 1,254 paired cursor positions.
- [Replacement checks](tests/test_replace.py) compare per-clock bytes, reset and commit against independent service calendars for 101 reset positions and 80 randomized job pairs. The [recovery viewer](tests/recovery.cjs) checks all 101 positions.
- [Service tests](tests/test_stream.py) build a separate calendar, pack the expected matrix bytes and compare every port sample across 96 seeded cases. They also move reset through all 96 active clocks of a single run and one clock beyond it. The two independent timing references check all 180 sweep rows. [Port viewer checks](tests/service.cjs) cover 456 synchronized positions.
- [Inspector checks](tests/inspector.cjs) use a small DOM adapter to exercise selection, tracking and stepping across every stored trace. They check application logic only. The final stage of `make check` regenerates the synthetic inputs, graph, traces and sweep in memory and compares them byte for byte. Use `make demo` to rewrite those files intentionally.

## Scope

This is a model of one specified architecture. It provides serial, whole-panel and resumable modes, counts cache slots in panels and injects deterministic global holds. Exact planning covers all three modes up to eight output tiles. The resumable planner assumes known periodic masks and a cold job without reset or replacement. Its bounded search extends to 128 tiles and can miss the optimum. Unknown-start search is exact within eight tiles and one million route/offset pairs. All timing numbers are simulated. RTL equivalence, physical power, area and device throughput remain unmeasured.
