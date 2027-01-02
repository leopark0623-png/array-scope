# Development checkpoints

[Back to ArrayScope](../README.md)

## Verified baseline

The C++17 mesh executes fixed and arbitrary tile orders. The Python planner gives an exact small-instance reference. The offline viewer exposes 32 traces. Keep the seven-miss edge case as a regression. Run `make check` before changing the contract and again before publishing any change.

## Verified milestone — one-tile lookahead

The [memory inspector](../overlap.html) compares six pairs of bus and mesh timelines. The model now has a bounded staging buffer, one transfer port and per-transfer service intervals. The search subtracts hidden clocks and no longer skips search just because the cache fits the workload. On 5 × 7 × 10 with five slots, 28 extra bytes and 8 B/clock, row and optimal both read 105 bytes but finish in 98 and 93 clocks respectively.

Maintain both stable baselines. At 8 B/clock a 32-byte stage saves 20 of 160 clocks on the full snake example. At 2 B/clock the whole-panel rule reverses the expected effect of holds. See [experiments 03 and 04](../README.md#can-a-buffer-save-time-without-reducing-traffic). Preserve this counterexample.

## Verified milestone — resumable reads and reset

The [port replay](../handshake.html) shows a partial read, a held offer that delays a store, a split write interrupted by reset and a cancelled read. [The independent calendar](../tests/test_stream.py) checks accepted and held bytes at each clock. The slow-bus case now takes 318 clocks without holds and 326 with holds. Preserve the 13 versus 16 clock regression and both one-clock losses in [the sweep](../examples/resume.csv).

## Verified milestone — first divergence in C++

[Register captures](EDGES.md) compare the real compute mesh with a geometric prefix reference at every edge. The three temporary mutations diverge at clocks 2, 3 and 10. Every failure reproduces with the input truncated at its first mismatch. Keep the signedness example as a case that passes a final-output check. The isolated probe accepts different tiles after reset.

## Verified milestone — output publication

The [recovery sweep](RECOVERY.md) checks a different post-reset workload and an explicit commit handshake. Keep the reset at 99 versus 100 regression. All 32 bytes can be accepted without a visible result. The independent sink test covers a retained previous snapshot and stale generations.

## Verified milestone — phase-aware scheduling

The [resumable search](PHASE.md) matches 43,920 exhaustive C++ replays across six configurations. Preserve the 48 versus 49 suffix reversal and the 147-clock tie with a 28-byte traffic gap. Keep a fixed-order fallback for bounded searches.

## Verified milestone — unknown starting phase

[Deadline lab](DEADLINES.md) compares a fixed schedule against every joint phase. Preserve the 12 B versus 18 B case where the worst achievable latency stays at 294 clocks for an optimal route, yet 180 additional routes meet the 300-clock deadline. The offset 9 witness moves one accepted beat from 134 to 78 and one store from 146 to 141.

## Verified milestone — bounded stalls

[Where stalls land](WAITS.md) computes tight fixed-route latency with a job-wide wait budget, replays nonperiodic beat delays and preserves the 28 versus 29 clock witness. All three exhaustive sweeps agree with the solver. Keep the browser timeline comparison and the reconstruction of a periodic mask from the same witness.

## Verified milestone — choosing the order before stalls arrive

[When the fastest order misses](MINIMAX.md) selects a static route against bounded delays. Preserve the budget 7 to 8 crossover and the eight-tile case that exchanges 14 bytes of traffic for one clock. Keep the read/write eviction sweep independent of the optimizer.

## Verified milestone — minimum staging capacity

[Buffer sizing](MINIMAX.md#how-small-can-the-buffer-be) uses monotonicity for ordinal stalls and checks the first feasible capacity against its predecessor. Preserve the 3 B to 4 B transition at deadline 38 and the cases where no stage is needed or no design fits.

## Verified milestone — cache and stage allocation

[Storage tradeoffs](STORAGE.md) compare nondominated designs under an input payload limit. Preserve the seven-byte reversal and both 84-byte points. Continue to separate allocated slot size, resident payload and actual read traffic.

## Verified milestone — resident cache replay

[Signed panel reuse](CACHE.md) feeds the resumable mesh from retained data. Preserve both stale-byte cases, the first divergent edge at clock 16, two 84-byte occupancy checks, reset isolation and the existing trace when inspection is off.

## Verified milestone — wait-sensitive failure reduction

[Operand tracing and reduction](REDUCTION.md) connect the first bad mesh edge to accepted bytes. Preserve the 400 to 23 clock reduction, all 21 single-wait positions and the cold restart of source history on replacement.

## Verified milestone — packed reads and multi-cell failure isolation

[Packed replay](PACKED.md) distinguishes corrupted input from a bad internal link. Preserve the 334, 218 and 68 clock comparisons, original coordinates, byte lanes and replacement after an aborted offer.

## Verified milestone — reset relocation

[Two-job replay](RESTART.md) reduces a 348-clock failure to 45 clocks. Keep the 33-clock decoy, identical-packet test, all 49 reset positions and the unmasked output comparison.

## Verified milestone — output isolation

[Output bank audit](BANK.md) distinguishes accepted data, provisional writes and the committed result. Preserve all 113 pairs, including the 26 changed outputs in the temporary variant, the address 5 shape change and the last-write and commit races.

## Verified milestone — retained output and capacity

[Three-job replay](RETENTION.md) tracks a visible matrix through cancellation and retry. Preserve all 61 reset positions, the 95/96 B admission boundary, the 87 B simultaneous peak and the commit race at clocks 92 and 93.

## Verified milestone — job-boundary memory allocation

[Partition search](PARTITION.md) compares 466 and 448 clocks under the same 264 B limit. Preserve the false 310-clock comparison, both one-byte boundaries and exhaustive checks against 1,064 C++ runs.

## Verified milestone — unknown common start offset

[Worst-case layout search](BLIND.md) separates phase-specific and shared decisions. Preserve the 467 versus 471 clock gap, the one-clock pause, all 7,776 comparisons and the reversed result when only the write mask shifts.

## Verified milestone — independent readiness offsets

[Independent port timing](ALIGNMENT.md) preserves all 451,008 C++ comparisons. Keep the missed publication at (0, 1, 1), the two setup costs, the slower individual run and the difference between 479 clocks with group information and 482 without it.

## Verified milestone — event-driven retry decisions

[Four observed bits](PAUSE_FEEDBACK.md) reduce the worst time from 482 to 479 clocks. Preserve the reset-only comparison, the 16-entry controller, all 4,096 editor assignments and the lost gain when a separate decision clock is charged.

## Verified milestone — one suppressed input handshake

[Lost read laboratory](DISTURBANCE.md) compares all 3,190 denials with a pinned action. Preserve the 13 decision-sensitive misses, the 15-clock prefetch penalty, both 64-entry replays and the collision at reset 280. Keep the clean starts and the protected-policy pass set intact when testing further changes.

## Verified milestone — two observation windows

[Repeat sampling](WINDOWS.md) recovers 13 deadline misses with a 16-entry table. Keep the short-demand and misaligned-window failures, separate latency charge and the exhaustive 3,190-target comparison. Of 372 remaining misses, 360 begin after the two windows. The [wait bound](WINDOWS.md#how-much-could-a-better-wait-recover) recovers only six of 155 pre-reset misses.

## Verified milestone — tile prefetch limits

[Matched denials](PRESSURE.md) recover 105 of the remaining 372 misses without losing a pass. Keep the 483 → 478 recovery, 477 → 482 regression and the one-clock sensitivity experiment. With fixed retry waits even a separate vector per disturbance leaves 429 misses if selection adds a clock.

## Verified milestone — preparing both retry actions

[Lookup timing](LOOKUP.md) separates serial, shared and prepared lookups. Preserve the last legal capture edge and both held-out masks. At constant average read bandwidth, paired retry misses range from 113 to 677 out of 1,020. Retain the 478 versus 488 burst counterexample.

## Verified milestone — independent retry channels

[Port overlap](PORTS.md) bounds the shared retry with advance knowledge of the lost byte. Preserve the 633-miss lower bound, 488 versus 478 case, simultaneous holds and last-store drain. Fixed caps with split ports reduce burst misses from 677 to 425 and longer-burst misses from 977 to 242. Keep the prefix-time counterfactual separate from implementable policies.

## Verified milestone — a single path with two pending requests

[Write priority](ARBITRATION.md) matches split elapsed time on 15,654 of 15,840 cases across 13 balanced masks. Preserve the phase lock at clock 333, read acceptance at 365, and the six differences hidden by the deadline count on 00011101. Keep the sufficient slot test separate from empirical ties.

## Verified milestone — retained memory to mesh replay

[Retry replay](PINS.md) links accepted bytes and cache hits to mesh registers through the initial commit, interrupted update and retry. Preserve the deliberately wrong sum at bus clock 368, replay clock 50 and isolated clock 1. Keep local clears separate from the 366,080 inspected PE samples in the paired software sweep.

## Verified milestone — observing the inputs before storage

[Input tap](TAP.md) separates two pairs of software faults that produce identical bus and post-edge records. Preserve clock 16, the prefetch for the following tile and the independent checks on the stored links. The index tag is a software diagnostic and is absent from physical-style vectors.

## Verified milestone — executing a packed recording

[Packed replay](REPLAY.md) drives the production C++ mesh directly from captured bytes. Preserve the two disagreements at local clocks 7 and 8, 496 next-mask trials and 457,600 PE samples including synthetic clears. A prefix can admit several depths. Keep independent constraints on all lanes when testing new drivers.

## Verified milestone — array size under a shared input budget

[Array sizing](SCALING.md) accounts for exposed transfers, useful MACs, wavefront losses and clipped cells. Preserve the latency reversal at 273 and 274 bytes. The current breakpoints assume an always-ready port.

## Verified milestone — read backpressure and paired guarantees

[Read calendars](HOLES.md) separate the 272 B worst-case crossover from the 274 B strict win for exactly two closed read slots per 64 clocks. Keep the five paired ties and the one-slot move that exposes a drain clock.

## Verified milestone — write timing and data stability

[Write rotation](SHIFTS.md) adds a dedicated store-wait counter and a paired replay. Preserve the held output at clocks 602 and 603, the later demand waits and all five losses at 273 B. The two masks still have equal spacing.

## Verified milestone — independent read and write patterns

[Buffer sizing](ENVELOPE.md) covers zero through two closures per direction every 64 clocks. Preserve the three write-only losses at 274 B and the seven-clock minimum at 276 B. The state bound depends on the period and the compute window. Before applying it elsewhere, test sensitivity to a changed service period and look for a way to check a whole family without enumerating every pair.

## Verified milestone — input lifetime

[Panel reuse](RECYCLE.md) addresses the 62-clock reversal with a last-use controller. A fixed byte pool reproduces the observed inputs. Preserve the 36 → 40 clock loss when exploring a guard on new offers. The fixed-address experiment below charges for copying the prefix. Keep the 62 offsets separate from the 64-clock envelope.

## Verified milestone — one slot writer

[Finite prefix copying](COPY.md) preserves the 60-clock gain when copies overlap stores. Keep the 110 → 112 reversal as a regression. The bank experiment below uses the same access rules for the fixed-stage and recycle policies.

## Verified milestone — bank conflicts

[Single-port banks](BANKING.md) now hold the mesh until every requested byte arrives. Keep both the 503-clock saving and the 62-clock penalty as regressions. Keep divisor widths as the compatibility baseline.

## Verified milestone — split writes

[Word boundaries](WORDS.md) now cover a one-fragment buffer and aligned offers. Retain the opposite winners at four open slots, the blocked store case and the cycle 43–45 handoff. Preserve same-clock reads as the baseline.

## Verified milestone — registered responses

[Response timing](RESPONSES.md) covers one pending packet, blocked returns, same-edge refill and final injection before reuse. Preserve the 935 versus 800 result, the 935 tie and the 223 versus 226 counterexample.

## Verified milestone — cancellation before commit

[Bank reset](BANK_RESET.md) tests 243 active cuts and two controls with same-shape replacement. Keep the elastic commit boundary at 113 and the simultaneous packet and suffix cancellation at 229. This mode clears the local response register.

## Verified milestone — replies that survive reset

[Late replies](LATE.md) isolates one preloaded tile. A missing reuse check first diverges at clock 3 and returns 6 instead of 35. Preserve the 960 matched schedules and the separate retirement and drain times.

## Verified milestone — delayed bank responses across tiles

[Shared returns](RETURN_PATH.md) compares 646 reset positions under two policies. Preserve the opposite 150-clock differences and the stale packet at clock 229 after slot reassignment.

## Verified milestone — bounded out-of-order returns

[The preloaded mesh](REORDER.md) now accepts up to four reads per tag, independent consumer stalls and repeated resets. Preserve the 28 slower four-slot cases and the partial guard failure at clock 3. Depth one remains the compatibility reference.

## Verified milestone — overlapping multi-tile reads

[Two bank credits](CREDITS.md) separate issue from collection and panel release. Preserve the equal-payload reversal at reset clocks 15 and 20, the flushed younger reply at 19 with delays 1,36,2 and the two obsolete reads still live at commit. The single-reset command remains available.

## Verified milestone — finite tags across repeated replacement

[Repeated resets](SERIES.md) now support up to 32 replacements and four memory tags. Preserve the early issue at 14 that passes numerical comparison, the 48-clock post-commit tail and the eight-slot saturation case.

## Verified milestone — finite reply addresses

[Wire-level replay](WIRE.md) separates the tag and slot from the memory scheduler's absolute issue clock. Preserve equality with the reference in 252 configurations and the substitution at 17 that only the input traces expose.

## Verified milestone — bounded duplicate lifetime

[Address reuse](GUARD.md) now compares waiting and sequence bits across 360 guarded configurations. Preserve the 149-to-116 clock reversal, the 97-to-52 fixed-latency comparison and the age-five failure.

## Verified milestone — one extra transfer on the shared port

[Shared-port replay](ECHO.md) preserves the legitimate pending request while one copy competes for service. Keep the held copy over slot reuse at edge 19, reset at 20, ready-only failure at 22 and 192-case timing sweep. Preserve the default fail-stop mode.

## Verified milestone — burst arbitration

[Three policies](BURST.md) now distinguish peak original wait from throughput. Preserve the 9-to-4 reduction at 62 clocks, the 614 rejected schedules and the reset at 26 that defeats a reservation. Keep the single-copy control.

## Verified milestone — bounded reset service

[Reset timing](RESERVE.md) separates 155 avoidable misses from 207 infeasible inputs. The two-reset policy meets all 621 feasible deadlines. Keep the held grant at 26, the second interruption at 30, the ready-low final offer and the post-commit drain in regression.

[Shared prefixes](../tests/test_causal.py) bound original service for a scheduler that sees only past and current resets. Reserve 2 reaches the bound on each feasible input, including all 117 gaps to the offline maximum.

## Verified milestone — read latency through drain

[Paced service](PACE.md) lowers 273 of 736 peaks without changing completion time or original service count before the final copy. Track the 168 cases with fewer issued reads separately. Preserve the reset pair at 21 and 24, the equal-traffic comparison at 26 and the offline gap at 27 and 30.

## Verified milestone — matching reads across issue and return

[Issue timing](ISSUE.md) separates inherited delay, head blocking, flight and response wait for a single-round dot product. Among 104,838 matched reads across four sequence widths, 445 shorter waits end at the same edge and four end later. Five jobs finish earlier through changed reuse timing. Preserve the two-bit reversal and the one-bit reset at 22.

## Verified milestone — slot priority and address capacity

[Rotating priority](ROTATION.md) matches the independent FIFO bound for its own prior traffic in 2,640 cases. It improves 14 runtimes but loses nine when one more read crosses reset. Keep fixed priority as the default. Preserve the 168 to 164 win, the 284 to 291 reversal and the late drain at edge 50.

## Verified milestone — variable flight and issue replay

[Chronological transfer bounds and exact replay](LAUNCH.md) cover the [22 versus 23 counterexample](../tests/test_rotation.py). Hold the prefix fixed and allow only deliberate waits after restart. The bound meets the shortest replay in 401 of 432 synthetic cases. Preserve the four-clock gap in case 2, the flushed reply in case 242 and the 114 to 84 clock example in case 432.

## Verified milestone — feedback under backpressure

[Completion-based prediction](PREDICT.md) improves 240 of 504 synthetic jobs and regresses on 60. Keep immediate issue as the default. Preserve case 404, where a constant flight and blocked acceptance add three clocks, and cases 463 and 480, where probing has opposite effects.

## Verified milestone — hidden queueing and held responses

[Response sampling](OFFER.md) separates first presentation from acceptance. A controlled one-clock deferral distinguishes 64 flight times where the original schedule distinguishes 62. Keep the 128 trials, both grids and the 29-clock regression in case 444. The conservative rule retains 6,439 exact clipped samples but loses useful information. Immediate issue remains the default.

## Verified milestone — interval feedback

[Receiver intervals](RANGE.md) cover 9,216 synthetic flights. Range recovers case 444 in 87 clocks while case 445 takes 109. Preserve the identical prefix, both opposite two-clock penalties, the capped rival and the 252 constant-flight schedules.

## Verified milestone — costs of individual decisions

[Prefix search](REGRET.md) accounts for all 2,885 clocks above the offline minimum across the original 936 jobs. Age eight and every-fourth probing both raise total clocks on 48 additional jobs. Keep both optional. Preserve the two complete C++ schedules for each positive cost and the independent short calendars.

## Verified milestone — targeted phase refresh

[Budgeted refresh](REFRESH.md) obtains a new odd sample at 32 in case 445 and reduces completion to 95 clocks. Keep the repeated-flip regression in 988 and the 469 adjacent budget comparisons. More observations can hurt completion. Immediate issue remains the default.

## Verified milestone — advance notice of backpressure

[READY preview](PREVIEW.md) separates memory and receiver uncertainty. A common C++ decision tree runs against four combinations per family and preview setting. Full receiver knowledge helps 18 of 120 families. Preserve the five-clock threshold in family 15 and the seven-clock residual in 101.

## Verified milestone — packed issue controllers

[Four policy layouts](POLICY_ROM.md) preserve issue decisions across 4,320 scheduled and 1,080 perturbed runs per layout. The pruned tree uses 47.5% fewer serialized bytes in aggregate than the original tree. Keep family 67 at lead 7 as a case where a pruned DAG wins, and family 101 at lead 5 as a late fallback regression.

## Verified milestone — state-indexed table reads

[Lookup profiles](DIRECTORY.md) include directory storage and compare every call against a separate word-address calculation. Keep the extra read at clock 3 in family 26, the large full-period scan in 62 and the fallback in 101. Logical accesses do not establish a clock budget.

[Timed policy reads](PORT.md) model one synchronous word per clock. An independent queue and address reference checks 8,640 timed runs. Keep family 15 at leads 6 and 63, including the live eligibility change and the reversal in last-response order between modes.

## Verified milestone — training with a synchronous read

[Five decisions](ISSUE_WINDOW.md) fits five rows in a single word. Preserve family 11, input 1 as a nine-cycle loss after a phase shift. Keep the delay-only comparison, the all-zero enabled word, and the separate exit reasons for the earlier tree. Two searches agree on 240 training problems.

## Verified milestone — selective deployment

[Deployment screening](DEPLOYMENT.md) freezes six enabled families before testing. Keep the 16 subsets of family 44 input 3, the equal-weight audit and the load-only comparison. The screening limit of two clocks fails four times. A single startup pause explains most of the aggregate gain.

## Verified milestone — bounded startup losses

[Startup bounds](PAUSE.md) compare both schedules on identical receiver words. The 24-clock experiment finds a 17-cycle loss despite equal separate maxima. A guaranteed 4,1 flight prefix is enough to isolate two phases where the pause never loses in this model.

## Verified milestone — observable history

[Learning from stalled reads](HISTORY.md) compares transfer and VALID observations across reset jobs. The gate defaults to immediate issue. Two VALID samples recover all eligible histories in the six-phase model under guaranteed continuity. Extending the set to 27 phases defeats every early rule tested.

## Verified milestone — learning through the final reply

[Read the last replies](FILTER.md) extends the experiment to 27 patterns. Observing the complete greedy job separates 414 from 444 on an always-ready bus. Patterns 212 and 242 can still look identical. Across the full weighted pair space the savings average less than one tenth of a clock per pair.

## Verified milestone — observation budgets across jobs

[Observation costs](EPOCH.md) compares three persistent states with full candidate intersections across 838 compatible transitions. For 16 jobs with a one-clock observation charge, a two-observation cap maximizes the lower of two synthetic mean savings but slows most intervals. Keep immediate issue as the default.

## Verified milestone — live return monitoring

The [two-bit listener](LIVE.md) reproduces the full final mask without a dedicated simulated stall in the four-read fixture. The [interactive lab](../live.html) shows a collision for every fixed one-bit return encoding. A transfer-count check catches every single data-bit substitution in complete frames. Two changed bits can still reverse a decision.

## Verified milestone — tagged responses through drain

The [tagged observer](WATCH.md) exposes every clock through the final stale transfer. An independent calendar checks 33,480 synthetic captures. A second tag can cost 15 clocks when the replacement job is cancelled too. A third can save 65 clocks to publication while saving only 22 through drain.

## Verified milestone — shared reply slots

[Allocation replay](ALLOCATION.md) checks two new policies against cyclic allocation. Four pooled slots matched six on the first panel. A second slow window exposed capacity limits and 213 losses relative to cyclic two-tag issue. Keep cyclic as the default.

## Verified milestone — guarded slot sharing

[Guarded Pool](POOL_GUARD.md) checks one bounded copy through sequence wrap, backpressure and reset. A one-clock violation aliases a fresh request in a receiver-level test. The paired study separates credit, address and reuse stalls. The second bit increased publication time on five of 8,370 pooled inputs with a copy.

## Verified milestone — conflicting copy deadlines

[Two-source replay](PAIR.md) separates impossible fixed prefixes from receiver errors. An exhaustive reference agrees with the C++ selector on 50,220 inputs. A matched pair requires opposite actions at clock 10 despite identical prior bus histories.

## Verified milestone — choosing before READY

[Bounded service](GUARANTEE.md) gives an exact rule for two first offers under per-copy stalls and shared resets. A finite game agreed on 55,440 cases. Reserving every edge still costs 7,224 clocks across 7,028 matched simulations with the earlier-release tie rule compared with current-READY service.

## Verified milestone — sharing the return port

[Port sharing](SHARE.md) checks 306,432 decisions and replays matched jobs under four policies. Greedy saves 10,971 publication clocks overall against Reserve but loses up to ten per job. Reset can cancel the extra reads and extend slot reuse stalls.

## Verified milestone — interrupted reads and reply IDs

[ID reuse controls](REUSE.md) reproduce all 719 losses. Matching the interrupted jobs’ issue counts offline removes every loss on that subset. A ten-ID layout reduces total publication clocks by 4.30% against eight-ID Greedy on a separate grid. It still loses to ten-ID Reserve in 62 cases.

## Verified milestone — timing across clipped tiles

[Collection timing](COLLECTION.md) traces the 62 one-PE losses and extends the comparison to a 2 × 2 mesh with four tiles. Both schedules pass the same 2,870 mesh cases. Greedy loses 156, including 12 with equal interrupted read counts. The [viewer](../collection.html) aligns packets by collection order.

## Verified milestone — finite memory bandwidth and request capacity

[Memory link study](QUEUE.md) compares six configurations on 891 common inputs. Doubling width with two entries reduces aggregate Greedy clocks by 6.64% and slows 17 jobs. A byte-stepped reference checks the C++ completion schedule, including service on reset edges.

[Oldest-ready service](OLDEST.md) isolates ordering at fixed width and depth. Two entries at four bytes per clock recover 21 clocks in the reversal. The [offline replay](../oldest.html) includes a five-clock loss at two bytes per clock. The audit separates live and cancelled ages, checks a first-beat bound and reports admissions per configuration.

[Registered decisions](REGISTERED.md) compare same-edge, serial and last-beat grants. In 962 matched runs at two entries and four bytes per clock, overlap saves 9.47% against serial. A third entry improves 17 of the 23 losses. Grant identity survives reset and the reference checks first-beat waiting bounds.

[Variable mesh shapes](SHAPE.md) extend the probe to 1,116 shapes. Two signed references and per-tile traffic counts check clipped edges. Adaptive bank rotation eliminates splits in the sweep. A 59-to-83-clock counterexample shows how a cancelled read can tie up the only queue entry.

[Explicit operands](OPERANDS.md) supply three signed matrix pairs to the finite-link probe. The sweep checks every ordered INT8 product under both layouts. The [offline comparison](../operands.html) shows bank assignments and the cancelled queue entry at reset. A corrupted obsolete reply demonstrates why final products alone cannot check the protocol.

[First divergent bus record](WITNESS.md) links a reused ID to its previous transfer and the expected tile, wave and operand. A temporary C++ fault changes a live byte. A zero multiplier masks the error, and a unit multiplier exposes it. The saved capture replays against independent Python and clean C++ baselines.

[Bounded counterexample reduction](REPLY_REDUCTION.md) searches 14,040 schedules and replays 53 candidates with paired multipliers in clean and fault-injected C++ builds. A fixed-coordinate crop cuts 415 records to 177. Moving the multiplier yields 158 records and separates first presentation from acceptance.

[Response stability](HOLDS.md) compares a stable stale byte, a late change and a one-clock pulse. The guarded receiver and independent monitor reject all 510 changed samples across two multiplier settings. The [offline lab](../holds.html) also covers cancellation during a hold and continuous readiness.

[Raw response capture](INGRESS.md) now records the rejecting edge before classification. The raw comparison catches all 52 synthetic log edits, including the 26 missed by event-only stability. The shape panel agrees across 1,502,882 completed-run clocks.

[Source-level replay](SOURCE_BYTES.md) locates stable corruptions shared by both records, then recomputes the dot products per tile. In six synthetic schedules it located all 1,480 single-bit injections. Of these, 472 left the final product unchanged. The [offline view](../source.html) separates cancellation of arithmetic errors from discarded reads.

[Link parity](PARITY.md) checks data before classification and compares sideband wires against packet packing. Both modes caught 1,665 single-bit faults each. Even changes in one byte and whole-word substitutions show the protection boundary. The [timing sweep](../examples/parity.svg) shows why fixed issue windows can invert performance.

[Matched read latency](READ_DELAY.md) removes the window advantage in the nine-read example. The [READY explorer](../read.html) shows a different inversion from replay contention. Of 14,101 pairs with two publication times, three favored packing. All three had periodic backpressure.

[Replay sizing](REPLAY_SIZE.md) checks minimum first-offer lifetimes against the adaptive game. The [two-read witness](../examples/replay_boundary.json) requires 21 clocks for packed parity and 20 for sideband. Of 8,219 excluded pairs, 328 lacked reset margin and 7,891 armed too late. Offline per-pair sizing admitted 7,807. The [reuse sweep](../examples/replay_cost.svg) shows the cost of a longer lifetime.

[Rolling replay](ROLLING.md) admits all 22,320 pairs at H = 20 including the 412 beyond the old cap. In 442 of 44,640 runs the second original slipped one clock. The [offline comparison](../rolling.html) shows the collision, reset locks and post-publication tail.

[Deadline-aware lending](LEND.md) isolates the grant rule across 44,640 runs. It eliminates 353 of 442 delayed second replies. All 89 remaining cases had an already held copy. The [reset explorer](../lend.html) shows why a two-clock saving can turn into a two-clock penalty.

[One response slot](ELASTIC.md) decouples queue admission from receiver delivery. The [offline viewer](../elastic.html) shows the reset and ID timing hazards. In 12,288 simulations the extra 45 logical bits helped mostly at depth one. The depth-two slowdown remains a regression.

[Queue capacity and tag priority](CAPACITY.md) isolate the stage from the outstanding limit. The receiver matched on all 4,608 capped comparisons. Rotation fixes the 124-to-126 reversal but introduces a separate 116-to-118 regression. The [viewer](../elastic.html) preserves both directions.

[Registered issue credits](RETURN_CREDITS.md) add 16.82% to total result cycles with one queue entry and 0.48% with two in the matched grid. The [viewer](../elastic.html#credits) shows a reset crossing, a reversal and the last credit arriving after publication.

## Verified milestone — bounded credit returns

[Return backpressure](CREDIT_SINK.md) separates storage from service width. Two credits per grant at fixed capacity saved 15.21% of aggregate result clocks in the direct queue. Preserve the [six original trace pairs](../credit-sink.html), especially the 195-to-196 ID conflict and the reversal under a fixed slow read.

## Verified milestone — sparse grant replay

[Reduce the ID conflict](BURSTS.md) from 12 double returns to four while matching all 55 issues and 176 sideband receiver samples. The [replay](../credit-sink.html#bursts) retains the full-length pair and the two-grant near miss at clocks 69 and 117.

## Verified milestone — every enabled clock

[Match the bus](../grant-lab.html) searches all 71 and 79 enabled clocks respectively. The [minimum and witnesses](GRANT_SEARCH.md) cover 2,616,088 schedules with up to four permissions. The lookup and exhaustive C++ observer agree on every first difference. Preserve all 108 solutions and the held VALID failures.

## Verified milestone — packed waveform import

The [VCD importer](WAVE.md) aligns two synthetic C++ traces to rising edges and rejects ambiguous input timing. The [viewer](../wave.html) shows the same one-edge sum error at local clocks 50 and 1. The output sweep localized 13,400 single-bit changes. Keep the 65-edge replay, the two-edge prefix and their clean controls for external comparison.

## Verified milestone — exact 22-bit partial sums

The [range study](ACCUMULATOR.md) bounds every signed INT8 prefix through depth 128 and constructs a collision at 129. Keep both C++ builds and the [endpoint explorer](../accumulator.html) in regression. Compare the extra readout logic against a conventional 23-bit design before drawing hardware conclusions.

## Verified milestone — split-K under a shared memory budget

The [depth sweep](SPLIT_K.md) compares 736 single-tile schedules against direct prefix arithmetic. The [explorer](../split-k.html) shows when an extra pass avoids partial-sum traffic. Retain the 2,048 and 2,304 byte crossover. Use this serial model as the baseline for contested memory ports.

## Verified milestone — in-place panel refill

The [refill controller](REFILL.md) overlaps split-K arithmetic and packed reads under shared or separate ports. The [replay](../refill.html) exposes a premature overwrite on clock 3. Keep the 31 versus 35 counterexample and the fixed-budget comparison.

## Verified milestone — delayed operand reads

The [queue model](PANEL_QUEUE.md) separates request, return and installation. Keep the [reset replay](../queue.html) and both 1,049-clock minima as regressions. The exhaustive sweep checks the search bound for fixed latency.

## Verified milestone — reset during a partial-sum transfer

The [spill port](SPILL.md) preserves accepted writes across a reset. Keep the [75 versus 96 replay](../spill.html) and 249 reset positions as regressions.

## Verified milestone — overlapping partial-sum stores

The [posted port](POSTED.md) orders writes by output pair and handles out-of-order completions. Keep the [14 versus 15 clock boundary](../posted.html) and all 754 reset replays.

## Verified milestone — a shared response lane

[Replay the ownership failure](../return-lane.html) and keep [clocks 37 and 39](RETURN_LANE.md) as separate detection points. The shared path covers input beats and posted completions through backpressure and one reset.

## Verified milestone — repeated resets

[Two resets](RESET_TRAIN.md) expose an unsafe one-bit generation comparison. Keep the grant at 18, the wrong result of 64 in the temporary build, and the 6,048 reset pairs as regressions.

## Job replacement under backpressure

[Fixed-shape replacement](JOB_SWITCH.md) now changes operands during recovery. The consumer monitor catches a reset and ready collision at clock 87. Overlap loses in 26 of 103 three-reset schedules despite no losses in 416 single-reset pairs. Keep both sweeps in `make switch-check`.

## Changing dimensions at reset

[Mixed-shape recovery](RESHAPE.md) now switches M, K, N and D. Keep the 4-byte and 8-byte collision replays, the word-two tail test and the periodic-service budget. The longest observed span in the seeded study was 3,249 clocks under a 6,408-clock envelope.

## Bounding the next publication

The [phase-aware bound](DEADLINE.md) now uses outstanding response deadlines, absolute mask phase, scratch capacity and the running spill ordinal. The 7,776-case sweep and two 2,048-run seeds found no underestimates. The new budget for the same 3,249-clock recovery is 4,473 clocks. Keep the 13 versus 76 clock empty-queue example to catch accidental ordinal resets.

[Descriptor timing](DESCRIPTOR.md) covers two read grants and atomic activation, including cancellation of a fully loaded shadow. Keep the 8 versus 16 example, all 64 paired captures and the interrupt tests. Both recovery bounds include explicit setup when selected.

[Delayed descriptor replies](FETCH.md) share a response port with posted spills. Preserve the 5/6/7 latency inversion, the double-grant mutation at clock 22 and the 256-reset slot lifetime. The one-entry controller drains cancelled replies before reuse. The phase bound can reserve spill slots during setup.

[Tagged reads](TAGGED.md) now overlap replacement work with cancelled replies. Preserve the 19 → 15 and 28 → 36 reversals, pre-edge ownership, reordered responses and 256-reset regression. Activation waits for every live tag. The comparison uses a fixed issue policy.

[Deferred issue](DEFER.md) preserves the nominal reply pair with programmed masks. Keep the two-reset reversal and the separate service calendars in regression. The offline replay compares all three policies. Eager issue remains the default.

[Return timing](FORECAST.md) separates the actual grant trace from a forecast. Preserve the missed grant at 15, the reset-at-4 penalty and the three-receipt bound. The exact result covers one scalar recovery.

[Two-reset search](ADVERSARY.md) finds legal grant sequences that exceed the greedy estimate by up to five clocks. Preserve the first miss at publication 18, the activation fence, the rare equal-delay tail and the timeout tradeoff. The request port is always ready in this search.

[Request stability](DUPLEX.md) now covers both grant directions, including the operand loads. Keep the held-tag mutation at clock 6, reset cancellation at 2, the 13–14 versus 10–17 recovery ranges and the per-direction gap checks. The calendars are external inputs.

## Verified milestone — shared setup port

[Descriptor arbitration](SETUP_PORT.md) now offers persistent round robin and two fixed phases in drained mode. Across 5,120 matched cases the peak recovery was 26 clocks for round robin and 29 for each fixed phase. Both fixed phases won on 71 inputs. Keep the reset-at-3 example, the direction fairness monitor and the external-grant replay in regression.

## Verified milestone — paired recovery budget

The [offline issue guard](ISSUE_GUARD.md) tests a timeout per latency pair against the eager trace for every supported reset pair on each target mask. On 9,600 inputs it cuts violations from 183 to zero. Retain the out-of-range 14-to-19-clock failure and the single-tag baseline.

## Verified milestone — reset bursts

The [paired state search](RESET_GRAPH.md) checks 71,203 reachable states across 131 delayed configurations. It keeps 90 under the three-clock budget for first reset 1–4 and subsequent gaps 1–5. Preserve the eight-reset failure, the six-clock peak and the direct prefix comparison. Longer gaps remain outside the contract.

[Scalar publication](COMMIT_WINDOW.md) now includes every common reset gap through the transfer edge, with and without output stalls. Among 90 settings, 50 can deliver different generations. Preserve the same-job five-clock penalty at X = 10 and the transfer boundary at X = 15 versus 16 in the [timeline](../duplex.html#commit).

[Alternating spill banks](SPILL_BANKS.md) tracks pending writes across a reset and checks the first reload and final sum. Preserve the two-reset wraparound fault and the 63-clock reversal in the [bank comparison](../duplex.html#banks).

[Job-specific delays](JOB_LATENCY.md) isolate the cost of a cancelled store from the reassignment of a slow response. The [offline comparison](../duplex.html#latency) keeps both the 63-clock reversal and the one-clock retirement delay reproducible.

## Verified milestone — clipped output replay

[Logical request replay](PAIR_REPLAY.md) distinguishes the first pair from the clipped tail across three depth passes and two resets. The [offline comparison](../duplex.html#pairs) covers 768 settings. At the same 28-byte budget a cancelled read can reverse the choice between local partial sums and an extra queue entry.

## Verified milestone — reload timing across reset

The [event predictor](READ_BOUNDARY.md) matches 4,096 C++ runs across the clipped replay grid, including 24,576 final request and reply pairs. The [offline plot](../duplex.html#boundary) computes each curve locally. Preserve both the drop at delays 20 to 21 and the crossover at 45 to 46 for reset 31 with mask 0001.

## Verified milestone — reset during a stalled grant

The [shared bus monitor](LANE_RESET.md) detects a stale selection at clock 17 before the first wrong transfer at 19. Preserve the [four reset placements](../return-lane.html#release) and the 201 triggering traces, including 174 with unchanged arithmetic and runtime.

## Verified milestone — priority after a solo response

[Two round-robin policies](TURNS.md) pass the same source fairness check. Their first differing offer occurs at clock 11 in the bounded dot-product search. The [matrix explorer](../return-lane.html#turns) shows the reversal at delays 8 and 9 for ready mask 00011.

Fixed read delays of 8 and 9 both preserve the reversal.

## Verified milestone — tracking clean partial sums

The [writer audit](CLEAN_PAIR.md) reconstructs retention and eviction at each merge. The [comparison](../return-lane.html#reuse) includes a same-edge forward, a 26-clock saving and a two-clock loss. Preserve all three when changing admission.

## Verified milestone — delay assignment and clipped output groups

The [timing experiment](TAIL_ORDER.md) holds delays fixed by logical operation across local hits. It isolates a response-order reversal at fixed completion clocks and a 4-byte tail that costs two full reloads. The [viewer](../return-lane.html#order) shows the assigned delay for each accepted transaction.

## Verified milestone — width-aware replacement

[Two new rules](WIDE.md) compare payload width and optionally protect a tail during a blocking reload. The [viewer](../return-lane.html#wide) shows opposite outcomes at clock 63. A reset mutation produces the correct matrix ten clocks early and fails both timing checks at clock 141.

## Verified milestone — distinguishing two faults

The [capture checker](DIAGNOSE.md) distinguishes a missed wait clear from a dropped upgrade using one reset bit. Without it the two 197-clock captures are identical. The [inspector](../return-lane.html#diagnose) separates first internal evidence from first source divergence. The read guard remains optional because its serial-delay results regress on mixed shapes.

## Verified milestone — arithmetic and ownership across job replacement

The [plan-based audit](HANDOFF.md) checks intermediate sums even in cancelled jobs, separates persistent and transient wait faults when the evidence permits, and requires a complete result handshake. The [reset sweep](../return-lane.html#handoff) identifies eight positions where the two policies publish different matrices.

## Verified milestone — setup across cancellation

The [descriptor checker](SHADOW.md) follows two configuration words across resets, delayed returns, tag reuse and interrupted installation. A temporary C++ fault writes stale replies. Every earlier trace field matches in 900 pairs, but the [write enable](../return-lane.html#shadow) distinguishes all 604 pairs that exercise the error.

## Verified milestone — every receiver clock

The [two-tag C++ gate](RECEIVER.md) drives the accelerator and a standalone pin replay. Its six logical state bits agree with a generation ledger across 540 legal transitions. The [sampling demo](../return-lane.html#receiver) shows ten writes that disappear from a handshake-only recording. The shortest failing input has two clocks.

## Pending and installed descriptor data

[Descriptor payloads](PAYLOAD.md) now expose a reversed pair of fields at clock 9 even though write enables and publication agree. Six legal jobs give unique nonconstant signatures for all 31 variable bit positions. Tests identify all 1,457 single faults injected into the resulting captures. A separate 54-clock setup scan reproduces the six installed records and finishes one sentinel product.

## Missing installation records

[Diagnose a lost row](LOST_ROW.md) recovers the missing job index from the surviving fields. For all seven loss positions, a 61-clock setup scan distinguishes all 1,457 modeled single faults. The decoder also reports multiple compatible explanations for the old six-job plan. A temporary C++ logger reproduces one ambiguous capture.

## Trace buffer service

[Trace FIFO sizing](CAPTURE.md) compares dropping and holding installation records under a separate periodic consumer. A raw stream requires three slots for all 16-of-28 patterns at seven-clock spacing. Packed requires two. The replay assumes the entire source can pause.

## Independent trace readback

[Trace reader](TRACE_READER.md) compares two-tag readback against unreserved and serial admission. Credit reservation avoids overflow in the matched grid. In 84 of 3,312 cases the marker reaches the sink before all cancelled reads retire.

## Finite trace storage

[Ring replay](RING.md) separates address reuse from tag retirement. Reuse on delivery preserves all checked streams, including 311 runs where a cancelled read samples a newer job. The negative control exposes a wrong owner even when the output bits match.

## Live trace backpressure

[Coupled capture](COUPLED.md) gates split-K on a full trace path. An independent timing check covers 1,800 runs with zero or one waiting word. Two addressable words beat one address plus a register in 243 settings and tie in 57. A reset witness shows that issuing earlier can expose a read to a slower retry.

## Spill responses during a producer hold

[Independent returns](SPILL_ARRIVALS.md) let pending partial-sum traffic reach the controller while trace backpressure stops the array. In 450 paired simulations, 337 responses arrived on held clocks. A three-entry limit failed in 64 settings. The controller keeps each of four request reservations through retirement, bounding the backlog at four.

## Admission with limited response storage

[Spill credits](SPILL_CREDITS.md) bound outstanding requests across resets. The three-slot overflow now completes in 178 clocks with recycling. In the staged reset example, changing delay assignment reverses the ranking of strict admission and recycling. Keep both assignments as controls.

## Separate read credits and write acknowledgements

[Split replies](SPLIT_REPLY.md) share one retirement lane. Two read credits match four shared credits with one reset in the matched grid. A second reset delays a new read by ten clocks. Older write acknowledgements take 23 grants while reads wait across 14 settings.

## Bounded read priority

[One pass per write](BOUNDED_REPLY.md) keeps one retirement lane. The 300-case comparison finished earlier in 18 cases and tied in 282. In a separate 640-case reset sweep, earlier reads delayed publication in 12 cases. Replaying an extra cancelled request explains one five-clock loss.

## Descriptor reply bandwidth

[Separate descriptor replies](DESCRIPTOR_LANE.md) removed all 12 read-priority losses in a 640-case grid. Two resets expose the limit of that benefit. At first-write delays of 60–64 clocks the new job installs 15 clocks sooner and waits 15 clocks for its first address.

## Bounded turns on one reply port

[One shared lane](REPLY_BURST.md) can recover 1,736 of the 4,072 aggregate clocks saved by separate ports. The interface checker tracks the stalled winner and grant bounds. In 28 of 640 inputs the two-word policy delays publication relative to spill first. The trace reader can hold an early installation until the same elapsed edge while shifting the producer's grant phase.

One staging entry reverses all 28 publication losses, but 24 joint completions still tie. A second trace word saves 18 clocks of joint completion in all 28 matched pairs.

## Reader recovery with a fixed payload budget

[Trace storage and read IDs](TRACE_BUDGET.md) separates two live response credits from two to four physical IDs. A record calendar checks reset-free transfers. The edge ledger checks cancelled reads across resets. Adding a third ID speeds joint completion in 40 of 48 two-reset cases, but delays 14 of 79 cases in a separate longer-retry sweep.

## Retry timing under cancellation

[Retry admission](RETRY_GUARD.md) preserves the earliest undelivered record and checks progress after the final reset. Both restrictions reduce discarded attempts in some inputs, but neither improves aggregate joint time at any tested ID count in either sweep. Keep eager issue as the default.

## Reader reset reduction

[Exact subset replay](RESET_SUBSET.md) preserves matrix, delivery and drain rankings while checking the signed workload and trace on every run. Keep the four-to-one counterexample, the opposite rankings under Head and the tie-breaking case. Single-deletion checks alone cannot prove shortest length.

## Timing effects of individual admission decisions

[Guard cutoff replay](RETRY_PATH.md) separates the four changes behind a seven-clock loss from the single change behind the same loss on a shorter schedule. Preserve the dense cutoff comparison and the negative control at edge 142. The ordered effects depend on the Eager suffix.

## Bounded reservation after cancellation

[Cooldown](COOLDOWN.md) tests a seven-clock limit against three other policies. Preserve the paired prefixes, the five-clock loss and the 173-clock stress gap. Eager remains the default.

## Partial trace transfers

[Trace link](TRACE_LINK.md) varies output width at fixed ring storage. Preserve the reset at edge 55 that discards three accepted bytes and the isolated reversal at 87. A faster overall drain can coincide with a later matrix result.

## Independent receiver reset

[Keeping the registered head](KEEP_HEAD.md) preserves accepted bytes and held offers through synchronous reader resets. Keep the reset at 55 and the three-reset loss at 148 as separate checks. The latter exposes a younger reply that arrived before the reset but was discarded behind an outstanding older read.

## Out-of-order replies across reset

[Both-slot retention](KEEP_SLOTS.md) keeps registered replies, repairs a missing head and preserves byte order. Reproduce the 54-clock saving and the 14-clock loss with the same capacity within each pair. Keep the 104/105 collision test and the eight-edge bounded check. The cost of the extra tag check in hardware remains unknown.

## Shared request and return slots

[Port timing](PORT_PHASE.md) separates request waiting, memory delay and return waiting. Keep the grant at 217 after reset 215 as a test for a stalled request. Preserve both equal-delay controls and the two 196-clock runs with different bottlenecks.

## Two active memory clients

[Two readers](TWO_CLIENTS.md) compete for both grants and returns. Preserve the 214/215 intervention, the 28-read control and the single-ring case where publication becomes the last event. Check client fairness on open opportunities, independent of the final time.

## Multiple outstanding reads and a stalled sink

[Peer reservations](PEER_WINDOW.md) now last through sink acceptance. Preserve one-slot replay parity, per-word progress checks and the 150 request collision. Changing the trace ring from one word to two reverses a 21-clock loss into a nine-clock gain in the 12-read example.

## Variable latency and ordered delivery

[Return order](PEER_ORDER.md) compares three policies at equal data capacity. Preserve the locked offer at 48, the trace race at 65 and the reuse collision at 70. Keep the fixed-delay equivalence tests and the per-word progress bound.

[First mismatch](PEER_AUDIT.md) checks 16 port signals against recorded issue inputs. Preserve the four-edge lock witness, the 54-edge burst prefix and the distinction between malformed logs, incomplete prefixes and drained histories.

[Issue plan](ISSUE_PLAN.md) predicts requests under eager recovery using workload-derived installation dates. Keep the missing and extra retries at 7, the silent reset at 27, all 96 placements and the AS1 port-only regression.

[Sink probes](SINK_PROBES.md) compare three temporary C++ changes across two workloads and eight directed inputs. Preserve the held byte at edge 13, the four-wire minimum for the two workloads and the one-bit counterexamples that force eight data wires.

[Streaming trigger](SINK_TRIGGER.md) predicts each byte from the descriptor schedule, including stalled cycles. Keep the 21 parity misses, the 15-clock continuous history bound for this sweep and the equal-budget 128 versus 192 reset comparison.

[Reset attribution](RESET_ORIGIN.md) checks 4,186 two-reset schedules against individual deletions. Preserve the 246 newly exposed and 246 masked failures, the skipped clear at 12 and the three-reset counterexample at 12, 16, 17.

The prefix predictor matches the first skipped clear and stale byte count for both response masks using 60 clean histories per mask. Preserve the 67 missed activations and 372 false alarms from single-reset OR under the slower mask.

[Capture duration](VISIBILITY.md) separates pending retries, protocol violations and timeouts. Preserve the 339 late alarms under eight-clock service, the 92-clock prefix and alarm at 105, and deadline renewal on 64 directed triples. Keep the clean comparison independent of observed timing.

[Reset observations](RETRY_HINTS.md) compare two post-edge flags across 2,210 schedules. Preserve the fixed-turn control, the response at reset 88, and the two-bit false timeout at 33 before the valid offer at 41. Keep the three-bit corruption limit visible.

[Output replay](CELL_TRACE.md) joins individual PE updates, panel merges, staging, publication and final descriptor offers. Preserve both orders of the arithmetic and recording faults under pacing, plus the clean word accepted at 118 before publication at 154.

[Replacement replay](GENERATIONS.md) checks cancelled and surviving wavefronts through staging and publication. Preserve the 37/38 and 83/84 boundaries, 22 equal-valued stale returns and 22 sign-reversed controls across 264 clean and 264 injected runs.

[Spill source replay](SPILL_SOURCE.md) follows each accepted word through pending, retained and external reloads. Preserve the stale lane at 49, the same-edge exchange at 48 and the six losses in 366 equal-budget comparisons. Keep the earlier width-changing fault injection runnable with `make reshape-check`.

## Verified milestone — retaining two partial sums

[Reusing idle request slots](SPARE.md) eliminates all 242 external pair reloads on the original 366 cases without a latency forecast. Across 525 additional mask and shape cases, two copies beat overlap 323 times, tie 195 times and lose seven times. The worst regression costs six clocks. The occupancy replay checks that clean copies and pending requests fit in the same table.

## Verified milestone — accounting for read waits

[Read wait replay](RELOAD_WAIT.md) attributes the seven losses to six fewer base clocks and twelve more alignment clocks. Contention totals do not change. All 105 fixed-delay comparisons favor evicting the younger return over evicting the older one. Keep the variable-delay reversal (277 versus 271) as a regression.

## Verified milestone — read state across cancellation

[Read state replay](READ_STATE.md) detects 64 injected overwrites that leave all final matrices unchanged. A one-clock shift gives 64 clean controls. A separate three-read trace distinguishes 99 slot-clocks from 64 occupied clocks and exposes a stale reply after the live response.

## Verified milestone — buffered reads and joint completion

[Buffered reads](BUFFERED_READ.md) tracks post-edge writes and both response lanes through holds and cancellation. Read 8 changes ownership outcome across 11 reset positions. At fixed reset 88, all 128 delay pairs save 13 publication clocks and 74 save zero joint clocks.

## Verified milestone — sizing a trace ring under periodic service

[Ring sizing](RING_SIZE.md) predicts six dates per record and the smallest ring that avoids producer holds. All 360 predicted depths and their smaller neighbors were replayed. At equal two-word storage, a staged address and two direct addresses can publish together but drain 130 clocks apart.

## Verified milestone — ring depth across reader resets

[Reader reset and joint deadlines](RESET_DEPTH.md) separates a no-hold bound from deadline feasibility. An event predictor matched 2,976 C++ runs. Under open service with 32-clock retries, six direct words guarantee a 107-clock finish across the tested single resets. Eight prevent all producer holds. With reset at 57, only two words meet a 100-clock deadline.

## Verified milestone — reset injection through trace delivery

[Recovery grid](RECOVERY_GRID.md) covers nine designs and up to two reader resets. The 92-clock cutoff misses ten deadline violations for three IDs with head retention. Extending the second reset through edge 126 reveals a 152-clock worst finish even with four IDs and both slots retained.

## Verified milestone — fixed bandwidth and unknown sink phase

[Service search](SERVICE_SEARCH.md) recomputes the reset window after each first reset. Among 72 designs, adjacent return slots reach 151 clocks at best and alternating slots reach 145. The independent model matched 1,876,208 reader completion times. Keep the collision at 63 and 98 and the 170-clock failure with resets at 30, 44 and 76.

## Verified milestone — sharing a port under a joint deadline

[Bounded peer admission](SHARED_DEADLINE.md) meets 147 clocks for arrivals 0 through 54 with one eight-read burst. The independent calendar matched 1,901,970 joint finishes. Preserve the return collision at edge 36 and request collision at 75. Worst peer turnaround increases from 65 to 71 clocks.

## Verified milestone — simultaneous service limits

[Dual deadlines](DUAL_DEADLINE.md) rules out all 18 fixed schedules with one outstanding peer read at joint and peer limits of 147 and 65 clocks. Two outstanding reads meet both at 101 / 1010. Keep the witnesses at arrivals 0, 34 and 48.

## Verified milestone — variable peer latency

[Per-read latency](LATENCY_JITTER.md) exposes a deadline miss at edge 47 when only the seventh read slows. An arrival-only table covers all 256 mixes of five- and six-clock reads at 147 joint clocks and 48 clocks of peer turnaround. Preserve the collision and unmerged audit.

## Verified milestone — receiver backpressure

[One missed transfer](SINK_STALL.md) separates memory return from receiver acceptance. At arrival 21, holding reply six changes joint completion from 147 to 152. The new start table protects both deadlines with worst peer turnaround 56. Preserve the 49-arrival lower bound and held-word checks.

## Verified milestone — early slot release

[One output word](OUTPUT_BUFFER.md) allows earlier issue under one pause of up to three clocks. With a 65-clock peer budget the tightest joint limit falls from 149 to 146. Preserve the two boundary failures, stable head checks and concurrent drain and refill cases.

## Verified milestone — output ownership

[Storage probes](STORAGE_AUDIT.md) distinguish the word accepted now from the one retained for later. Preserve the 16-edge refill counterexample and the 16 incomplete endings after all reservations are released.

## Verified milestone — two interruptions

[Split stalls](SPLIT_STALL.md) cover 109 hold choices under a three-clock budget. At starts 48, 56 and 68, slot retention now reaches 149 clocks instead of 148. The arrival-based guarantees survive. Preserve the delayed second offer and the shared-page chart isolation test.

The paired replay test checks all latency patterns and subsets of resets 29 and 84. At start 48 and phase 3, the 148-clock miss in the selected split requires both resets and delays 6, 5, 6 on reads 4–6.

Prioritize external HDL comparison. For software, test whether a controller that observes the peer receiver can improve the trade-off at a fixed deadline. Specify exactly what is visible before each decision, require identical decisions on indistinguishable histories and compare with the arrival-only bound.

## Verified milestone — one sampled ready bit

[Phase admission](PHASE_ADMISSION.md) meets joint limit 145 and peer budget 65 with two slots and one output word. The pulse controller reads trace ready at edge 40 and opens edge 41 only on a low sample. Keep the phase-0 and phase-1 conflict at arrival 40. At limit 148 the useful phase grouping changes.

If HDL simulation remains unavailable, test a single phase slip after sampling. Compare an irrevocable decision with one that waits for a confirming observation. Enforce identical launches on identical observed prefixes and keep the clock independent of trace resets.

## Verified milestone — one stretched ready interval

[Phase slip](PHASE_SLIP.md) inserts an optional idle edge at 41. At joint limit 148 a single ready sample at 43 reaches the causal bound of 50. The phase-3 conflict at arrival 34 rules out 49. Preserve that pair and the ordinary 32-bit mask limit.

Prioritize external HDL comparison. For the next timing study, relax the known stretch location. Check whether the launch rule can survive an unknown onset, with a shared stimulus before each divergence. Keep an independent unmerged subset for cross-checks.

## Verified milestone — unknown delay location

[Unknown onset](UNKNOWN_SLIP.md) allows any scheduled ready pulse after edge zero to move one clock late, shifting the remaining train. The previous policy can miss 148. At 150 the arrival-only rule achieves 49, matching the unchanged-prefix lower bound. At 149 the causal optimum remains between 50 and 54.

Keep the external HDL comparison first. If unavailable, separate already-delayed prefixes at 149 by their first missing pulse and test whether observing the change can close that four-clock gap. Cross-check the resulting decision tree on an unmerged subset before claiming optimality.

## Verified milestone — deciding after a missing pulse

[The edge-38 decision](SAMPLE38.md) resolves the 149-clock case at 52 peer clocks. Only a raw ready sample at 38 can improve on the arrival-only guarantee of 54. The lower bound also applies to a controller watching the entire past ready history.

Prioritize external simulation. If unavailable, move from admission search to trace diagnosis. Preserve the first mismatched transfer and its preceding ready and valid history when comparing a captured stream with the C++ model. Test missing, duplicated and shifted samples against synthetic fixtures before using HDL traces.

## Verified milestone — distinguish a recording error from a held word

The [sink probe](SAMPLE_GAP.md) records ready independently of acceptance. On 128 synthetic clocks the two-bit source marker resolves all 16,256 drop/repeat pairs, including 1,628 invisible without a marker. Keep the stale refill as a negative control. Run `make sample-gap-check` and `make peer-audit-check`. The [offline demo](../sample-gap.html) shows how two directions can fit one toggle trace.

Preserve the external HDL comparison as the priority. While awaiting a simulator, test how a marker restart or a second error can mimic a valid single pair and identify which conclusions require a trusted capture boundary.

## Verified milestone — resolve burst losses with independent counts

The [bounded decoder](BURST_CAPTURE.md) accepts up to three arbitrary losses and one duplicate. The [burst panel](../sample-gap.html#burst) replays 507 pairs of identical logs. All 15,750 three-in-a-row injections resolve with 24 trusted counts. A disjoint set of counterexamples proves the schedule length is minimal on this trace. Keep the marker restart that mimics a loss as a negative control. Run `make burst-capture-check sample-gap-check`.

The next capture risk is a faulty reference or marker. Before relying on recorder diagnostics for a mesh, test the pin-level monitor against a correct arithmetic result delivered on the wrong edge, including valid holds and reset. Keep external HDL simulation first when available.

## Verified milestone — observe mesh progress from three accumulator taps

The [timing self-test](ADVANCE.md) reconstructs a square tile's global advance schedule from one recorded bit per clock. Keep the clock-4 delay invisible on the all-odd baseline. Run `make advance-check` for the 1,001 schedules per stimulus, packed replay and all 65,536 fixed XOR masks per 4 × 4 input. The [offline panel](../advance.html) also shows why one detected delay does not establish coverage.

When an HDL simulator is available, compare the sampled bit and full register stream against the C++ and prefix references. Otherwise examine local enable faults where one lane stalls independently. Preserve examples that cannot be distinguished using the global signature.

## Verified milestone — distinguish one local write delay from two

The [local write test](LOCAL_WRITE.md) compares complete C++ traces with a geometric reference under four schedules. Five XOR bits separate singles from simultaneous pairs on an all-odd tile. Keep the four-bit optimum of 144 collisions, the even-product misses and the three-delay counterexample as negative controls. Replay all 322 injections in the [offline experiment](../local-write.html) or run `make local-write-check`.

Prioritize external simulation of the signed PE and mesh when available. For the next software check, allow a recorder error as an alternative explanation for the same mismatch. Return every supported cause and quantify how much extra observation resolves it.

## Verified milestone — separate recorder errors and locate both writes

The [byte recorder](WRITE_CAPTURE.md) identifies each single or simultaneous pair and distinguishes a single flipped sample bit under the one-incident model. Run `make write-capture-check` and [replay the collision](../write-capture.html). Retain the two-bit recorder error as a negative control. The direct input counts are structural estimates only.

If external simulation is still unavailable, test the byte stream across consecutive tiles with partial boundaries, resets and interrupted drains. Check whether a capture aligned to the wrong tile can produce a plausible diagnosis. Keep raw register traces as independent evidence.

## Verified milestone — recover the output tile from one aligned frame

The [origin experiment](TILE_ORIGIN.md) uses the same mesh for 12 tiles and two cancellations. The [interactive replay](../tile-origin.html) compares untagged, binary and protected reset bytes. Run `make tile-origin-check` for the 5,136 cases, the wrong-attempt counterexample and the reset mutation at clocks 14–16.

## Verified milestone — timed mesh capture under port backpressure

The [port audit](PORT_CAPTURE.md) checks the C++ stream against independent byte queues and geometric PE states. Run `make port-capture-check` to replay the [six timelines](../tile-origin.html#port), capacity sweep, reset sweep and transient output mutation. Keep the 381 → 399 → 381 clock comparison and the clock 19 failure as separate regressions.

## Verified milestone — live store stability

[StoreWatch](STORE_WATCH.md) checks denied writes through acceptance or reset without enabling the clock log. Keep the [four-bit escape](../tile-origin.html#storeWatch) and the 134,144-clock run in `make port-capture-check`. The exact and indexed variants agree on all 106,104 one- through three-bit trials in the three replay windows.

[Accepted-byte checking](STORE_REFERENCE.md) now covers stable errors across split INT32 writes. Both arithmetic modes located the flipped low bit at every one of 616 stream positions. The [reset replay](../tile-origin.html#storeReference) distinguishes a cancelled offer from a bad acceptance followed by a clean retry. Preserve these cases in `make port-capture-check`.

## Verified milestone — accepted bytes versus published data

[Snapshot checking](SNAPSHOT_CHECK.md) distinguishes producer errors from changes across the output bank. Preserve the [two identical results](../tile-origin.html#snapshotCheck), 120 swaps and 26,244 small-domain interval checks in `make port-capture-check`.

## Verified milestone — write destinations

[AddressWatch](ADDRESS_WATCH.md) observes actual byte writes without retaining an address trace. Preserve the [equal-value counterexample](../tile-origin.html#addressWatch) and the independent 6,048-case byte experiment. A word-start tap sees every whole-word exchange during writing. An exchange after writing bypasses every address tap.

## Verified milestone — one address comparison per accepted transfer

[Lane rotation](LANE_ROTATION.md) covers the persistent error at each of 16 offsets by transfer 16 on the alternating 8-byte example. The [replay](../tile-origin.html#laneRotation) shows why an abort delays this to transfer 17. Preserve the five calendars and 320 injections in `make port-capture-check`.

## Verified milestone — shared phase with a coverage bound

[Shared phase](SHARED_PHASE.md) uses three logical phase bits on the 8-byte example. Preserve the [aborted prefix](../tile-origin.html#sharedPhase), all 416 injections and the 556 selector configurations. Require sufficient completed largest tiles before claiming offset coverage.

## Verified milestone — a masked error from stream to isolated tile

[The signed multiply replay](MASKED.md) connects stream clock 100 to replay clock 34 and local clock 2. Preserve the 256 ordered subset results, the two-term false pass and the shortest three-term cancellation in `make masked-check`.

## Verified milestone — checking a separate drive and capture

[The six-edge inspector](../masked.html#capture) separates operand edits from register discrepancies. Preserve the [two runs with the same nine differing locations](CAPTURE_IMPORT.md), all 3,072 single-byte cases, 128 complete operand sets and 270 register field edits. The interface has Node tests with a simulated document.

## Verified milestone — hold and resume timing

[The timing comparison](HOLD_TIMING.md) checks the supplied drive and observed stability separately. Preserve 924 schedules per operand set, both directions of each adjacent timing exchange, the zero tile and the stable multiply error. Keep the strict six-edge mode and [hold inspector](../masked.html#holds) in the same offline page.

## Verified milestone — observing advances through the full wavefront

[One bit from mesh state](MESH_PHASE.md) exposes a timing exchange at stream clock 29 that leaves the five recorded cell fields unchanged. Preserve the [72 comparisons](../masked.html#phase), independent clock map, 32,768 active shapes and the single-bit recording ambiguity in `make mesh-phase-check`.

## Verified milestone — capture integrity

[Activity evidence](PHASE_EVIDENCE.md) compares a flipped phase sample with a moved hold in the running C++ controller. Preserve the 72 depth-nine pairs, the depth-one gap, the [interactive comparison](../masked.html#witness) and the coverage sweep in `make phase-evidence-check`.

## Verified milestone — minimum activity monitors

[Product taps](TAP_PLAN.md) close the endpoint gaps for the dense common-enable model. Preserve the 105-source fixed pool, the 14-source peak selection, the independent disjoint-set certificates and the [layout editor](../tap-plan.html) in `make tap-plan-check`.

## Verified milestone — locating a missing MAC

[Missing product study](MAC_LOSS.md) separates an absent MAC from an addition-only fault. Preserve the 4,523 positions, zero-product trace, original count checks, three multiple-fault counterexamples and [interactive replay](../mac-loss.html) in `make mac-loss-check`.

## Verified milestone — checking the arithmetic behind each event

[Two accumulator moments](SUM_MOMENTS.md) locate the 2,306 numerically effective single addition omissions in the seven synthetic jobs. Keep the 2,217 zero controls, signed endpoint tests and [cancellation replay](../mac-loss.html#moments) in `make mac-loss-check`. Three wrong cells can pass both readings. Four errors can mimic one.

## Verified milestone — simultaneous omissions

[Three readings](PAIR_FAULTS.md) distinguish a nonzero pair from a single omission. Preserve the two-field interface, all 65,280 injected pairs, signed limits and [five interactive counterexamples](../pair-faults.html) in `make pair-faults-check`. In the mixed job, 1,238 injections still have two explanations.

## Verified milestone — diagnose the original edge

[Four residues](COMPACT.md) identify every tested pair in 97,920 trials. Keep the [switched rerun](../compact.html), zero-product control, three-as-two alias and five-cell cancellation in `make compact-check`. A change bit on a repeat describes that execution only.

## Verified milestone — trigger across tile boundaries

The [stream recorder](FLIGHT.md) keeps 36-bit observations plus a five-frame window across blocked transfers. It caught the transient at controller clock 368 with 2,872 calculated bits against 10,400 for full capture. Preserve the [hidden +257 case](../flight.html), held samples and first-trigger test in `make flight-check`.

## Verified milestone — distinguish accumulator and control faults

The [packed guard](SUM_GUARD.md) catches +257 within 36 bits. Keep the [coverage map](../sum-guard.html), signed sweep, unequal cancellation and reversed +67,591 result in `make guard-check`. Moving a hold from clock 4 to 3 escaped both online triggers but failed the independent schedule comparison.

## Verified milestone — independent advance timing for one cold tile

The [advance monitor](CADENCE.md) checks observed enables against accepted transfers, configured stalls and an absolute reset. Keep the [shifted hold](../cadence.html), 288 timing mutations, 96 controls and 540 reset trials in `make cadence-check`.

## Verified milestone — timing across cached tiles

[Mode 2](CACHE_BOUNDARY.md) checks serial visits with independent cache stamps. Preserve the [202-clock counterexample](../cache-boundary.html), 210 redundant reads and 792 boundary resets in `make cache-boundary-check`.

## Verified milestone — staged reads across tile boundaries

[Mode 3](STAGING_WATCH.md) predicts the accepted prefix, held owner and first demand after stores. Preserve the [write-phase reversal](../cache-boundary.html#stage), the 144 controls, 56 faults and boundary resets in `make staging-watch-check`.

## Verified milestone — bank grants and local replies

[Mode 4](BANK_WATCH.md) checks unstaged bank service, including immediate, serial and elastic returns. Preserve the [clock 3 missed refill](../bank-watch.html), the 220 single omissions and the local cancellation sweep in `make bank-watch-check`.

## Verified milestone — reset arbitration with variable latency

[Mode 5](LINK_WATCH.md) follows an obsolete response across restart. Preserve the [second live read collision](../link-watch.html), the 213 reversed priorities and the 963 non-tie controls in `make link-watch-check`.

## Verified milestone — consumed operands after replacement

[Input validation](INPUT_WATCH.md) checks the actual mesh boundary and records the first mismatched operand or issue interval. Preserve the [identical-byte example](../input-watch.html) and all 288 fault runs with `make input-watch-check`.

## Verified milestone — per-lane issue clocks

[Mode 2](LANE_WATCH.md) matches accepted operands with grants before the next elastic refill. Run `make lane-watch-check` to preserve all 192 comparisons and the [clock 15 swap](../lane-watch.html).

## Verified milestone — operand origin within a single grant

[Mode 3](LANE_WATCH.md) tracks each operand from grant to consumption. The [selector replay](../lane-watch.html) compares routing faults with byte-only swaps and a row and column test pattern. Keep the identical-byte negative control when extending the monitor.

## Verified milestone — cross-port swaps on clipped tiles

The [corner experiment](LANE_WATCH.md#can-a-final-matrix-certify-a-swap-test) enumerates every active pair for its finite test suite. Keep the [zero column and equal-byte controls](../lane-watch.html#corner) in `make corner-check`. A signed extra column and an extra row both cover all tested sites but differ in clock cost.

## Verified milestone — timing a corner test before execution

The [phase planner](LANE_WATCH.md#planning-with-an-unknown-phase) predicted 480 pairs of synthetic C++ timelines including grant, acceptance and advance clocks. In 13 of 120 groups the two objectives chose opposite extensions. Keep both objectives and the [four-tile comparison](../lane-watch.html#planner) under `make corner-plan-check`.

## Verified milestone — paying for READY observations

[Adaptive sampling](LANE_WATCH.md#paying-for-observations) charges one clock per bit after reset. Keep the 4 × 4 case where launch timing alone matters and the 3 × 2 (side, K) case where the test also changes. The [interactive view](../ready.html) includes every reachable prefix of five examples. Run `make ready-plan-check` for 3,840 C++ executions and independent enumeration.

## Verified milestone — registered test selection

[Registered selection](LANE_WATCH.md#registered-selection) separates idle observation from the delay after a decision. The C++ flight build consumes a prefix table and replays the selected job. Keep both the [later grant with an earlier response](../selector.html) and the 5 × 5 loss against preselection. Run `make selector-check` for the 120-group comparison with a VALID-only control.

## Verified milestone — bounded launch ROM

[Selector storage](LANE_WATCH.md#selector-storage) includes missing branches and compares two packed C++ layouts under a hard bit budget. Keep the [64 to 65 bit transition](../selector-rom.html), the three-clock delay control and the case where bypass wins. Run `make rom-check` for independent enumeration, invalid images and replay.

## Verified milestone — shared launch decisions

[Shared branches](LANE_WATCH.md#sharing-branches) account for both child addresses. Keep the [18-bit counterexample](../selector-dag.html), the equal-target read and the case with no sharing gain under `make dag-check`. Search before pruning because a local tie can affect reuse elsewhere.

## Verified milestone — timing changes the observation history

[Lookup timing](LANE_WATCH.md#lookup-timing) compares reuse, retuning and one graph shared by two fixed timings. Keep the [clock 5 rejection](../selector-lookup.html), the 608 versus 620 bound and all 480 phases in `make selector-lookup-check`.

## Verified milestone — independent waits and launch timing

[Variable lookup waits](LANE_WATCH.md#variable-lookup-waits) separates a late result from a rejected launch. Keep the [four-clock miss](../selector-jitter.html), its stopping-time lower bound and the 4 × 4 storage tradeoff in `make selector-jitter-check`. A single static delay per group improves nine mixed bounds. Program size excludes the delay mechanism.

Rotating packet latency takes the reused 4 × 4 graph to [652 clocks](LANE_WATCH.md#stress-test-outside-the-search).

## Verified milestone — unknown latency rotation

[Hidden latency phase](LANE_WATCH.md#hidden-latency-phase) compares reuse, one shared program and phase-specific programs at equal graph caps. Keep the [652 to 628 example](../selector-phase.html), the 404 versus 396 information gap and the fixed-job packet checks in `make selector-phase-check`.

## Verified milestone — one latency change at a grant boundary

[One latency step](LANE_WATCH.md#one-latency-step) checks a change on the same edge as an elastic refill. Keep the [59 versus 60 replay](../latency-step.html), per-clock port audit, reset cases and matching 658-clock bounds in `make latency-step-check`.

## Verified milestone — two cumulative latency changes

[Two latency steps](LANE_WATCH.md#two-latency-steps) changes the optimal diagnostic from column to row. Keep the [604–606 replay](../latency-pair.html), exhaustive small clock pairs, held replies and the 674-clock lower bound in `make latency-pair-check`. Use `python3 -B examples/latency_pair.py --grid` to compare all 649,080 distinct-grant pairs including shifts and initial alignments.

## Verified milestone — choosing when to start one product

[Fixed product launch](LANE_WATCH.md#fixed-product-launch) adds a seven-bit stopping rule to the live C++ stream. Keep the [paired witnesses](../fixed-launch.html), the 26-tree check and both 74-clock extremes in `make fixed-launch-check`. Check all eight start times with `python3 -B examples/fixed_launch.py --grid`.

## Verified milestone — matched slowdown budgets

[Slowdown budget](LANE_WATCH.md#slowdown-budget) compares 78 rules with a common immediate reference. Preserve the [52 and 54 clock thresholds](../launch-risk.html), the three counterexamples covering all delayed starts and the larger array in `make launch-risk-check`. Run `python3 -B examples/risk_reference.py` for the independent wall-clock comparison.

## Verified milestone — alternating read phase

[Alternating read phase](LANE_WATCH.md#alternating-read-phase) adds a live read-pin bypass. Keep the [comparison](../launch-risk.html#phase) and all three workloads in `make read-phase-check`. Run `python3 -B examples/risk_reference.py` to check both phases independently.

## Verified milestone — registered read observation

[Registered read observation](LANE_WATCH.md#registered-read-observation) prices the pin sample and shifts the response tree. Preserve the [four matched traces](../launch-risk.html#registered), the infeasible budgets and the shared fallback in `make read-phase-check`. The independent wall-clock sweep now includes first load clock 10.

## Verified milestone — restart during launch

[Launch control](LAUNCH_GATE.md) checks every reachable pair of C++ and Python controller states for all supported start masks, delays, lookup waits and read modes. Keep the [four-edge counterexample](../launch-gate.html) and the first valid request checks in `make launch-gate-check`. This result covers software only.

## Verified milestone — reset at first acceptance

[Launch restart](LAUNCH_RESTART.md) connects the gate to the scheduler through a held read. Keep the [edge 6 example](../launch-restart.html), the phase-rotated suffix checks and the rejection of a reset one clock too late in `make launch-restart-check`.

## Verified milestone — interrupted panel loads

[Compare the three retry policies](../panel-restart.html) and [reproduce the byte counts](PANEL_RESTART.md). The simulator records accepted bytes per panel and gives reset priority through the first grant edge. Keep the 16 → 17 timing reversal, tail beats and repeated resets in `make panel-restart-check`.

## Verified milestone — reset with one bank reply in flight

[Inspect return timing](../response-restart.html) and [reproduce the comparison](RESPONSE_RESTART.md). Keep the deadline tie, held response, outstanding packet at commit and latency reversal in `make response-restart-check`. The single cancellation window ends on the first would-be response acceptance.

## Verified milestone — cancelled replies after publication

[Compare commit with quiet](../retirement.html) and [reproduce the return trace](RETIREMENT.md). Keep the 91 → 27 commit and 91 → 88 quiet comparison in `make retirement-check`. The C++ sink checks the published matrix on each extra edge. Python independently checks the cancelled payload and its release clock.

## Verified milestone — two cancellations before acceptance

[Inspect slot occupancy](../double-reset.html) and [compare admission policies](DOUBLE_RESET.md). Keep all 1,426 second-reset windows and the phase-29 counterexample in `make double-reset-check`. Reset wins over READY. A successful discard may fund a new grant on that same edge. Both policies cap occupancy at two packets.

## Verified milestone — registered slot feedback

[Compare two READY phases](FREE_SLOT.md) with `make free-slot-check`. The C++ model and independent event schedule agree on 409,216 pairs. With first-free admission, registration never helps in the single-pulse sweep. With three pulses per 64 clocks it helps in 76 cases and hurts in 1,413. Direct reuse remains the default.

## Verified milestone — bank due-time order

[Grant comparison](../latency-order.html) and [fixed-delay argument](LATENCY_ORDER.md). Keep the seventh-grant reversal and the periodic boundary case in `make latency-order-check`. The fixed scalar sweep has no earlier registered commits across 325,888 pairs. Preserve the distinction between a table property and an observation on tiled workloads.

## Verified milestone — sparse retry timestamps

[Experiment](RETRY_CAPTURE.md) · [Interactive recorder](../latency-order.html#capture). Preserve the five disjoint witnesses, five-bit collision and reset alignment test in `make retry-capture-check`. For 2,560 paired runs, five six-bit samples per run locate the first earlier acceptance. The result assumes matching grant identities.

## Verified milestone — detecting recorder replays

[Fault model and proof](RETRY_INTEGRITY.md) · [Inject a fault](../latency-order.html#integrity). Keep `make retry-integrity-check` alongside the clean sampler. Two-bit square-free tags rejected all 3,153,920 single disjoint block losses with equal-length immediate replays. The modulo-four control missed 368,640. Clean pairs retain two additional error flags.

## Verified milestone — swaps under backpressure

[Inspector](../retry-swaps.html) · [Experiment](RETRY_SWAPS.md). Keep `make retry-swaps-check` and the prior block replay tests. On READY 1 and 10, four symbols suffice to exclude wrong labels after one swap, eight guard every sampled value and fifteen detect every swap. The 11/14 and 3/5 controls reproduce different failures.

## Verified milestone — shared capture across eight READY patterns

[Replay the phase alignment](../retry-modes.html) · [Proof and limits](RETRY_MODES.md). Keep `make retry-modes-check` and the READY 1011 failure. Seven symmetric six-bit readings per run suffice for the eight-pattern set. The offline swap constraints change when taps move. Guard integration with the new sampler remains open.

## Verified milestone — issue timing under prediction error

[One-clock deferral](PHASE_WAIT.md) reaches the offline bound on the single-slow-phase sweep. Keep `make phase-wait-check`, including the 481 → 759 regression and additional shape checks. The simulator still needs an externally supplied phase.

## Verified milestone — learning from held replies

[Phase learning](PHASE_LEARNING.md) distinguishes backpressure from slow service with either READY history or first VALID. Keep `make learn-phase-check`, including the 535 → 651 failure, the 495 recovery and the 453 → 457 out-of-range hint. Delaying updates costs 20,406 aggregate clocks for the READY sensor across the synthetic grid.

## Verified milestone — recovery after a phase change

[Move the slow phase](../phase-drift.html) and [compare recovery policies](PHASE_DRIFT.md). Keep `make phase-drift-check`, including the held response at 140, waits at 443 and 444, and two indistinguishable histories with opposite costs.

## Verified milestone — probing a predicted wait

[Price a probe](../phase-drift.html#probe) and [reproduce the comparison](PHASE_PROBE.md). Preserve `make phase-probe-check`, including the change in preferred policy at 5/6 and first VALID at 418 versus 419 with identical transfers.

[Test the frozen rule](../phase-drift.html#policy) and [audit the held-out split](PHASE_POLICY.md). Preserve `make phase-policy-check`, including the opposite 80-clock outcomes under the same prefix and the 3,716-clock aggregate cost of one-edge delay with the rule enabled.

[Vary hint errors](../phase-drift.html#hint) and [check the first transfer](PHASE_HINT.md). Preserve `make phase-hint-check`, the indistinguishable pair at clock 435 and the 29-grant regression. The guard remains opt-in.

[Job progress](PHASE_PROGRESS.md) now uses precomputed bank thresholds. Preserve `make phase-progress-check`, the [clock 571 reversal](../phase-progress.html) and the 38-clock pilot loss. The targeted gains almost vanish when the initial phase varies.

[Setup on a running clock](PHASE_SETUP.md) separates launch alignment from a probe using a matched waiting control. Keep `make phase-setup-check`, the [65-point sweeps](../phase-setup.html) and the 7-to-8 edge transition. The 9,467-job crossover assumes independent starts.

[Back-to-back launches](PHASE_CHAIN.md) carry the absolute timing phase across commits. Keep `make phase-chain-check`, the [job seven reversal](../phase-chain.html) and the different eventual rates at starts 6 and 28. The long-run projections require deterministic, gapless launches.

[Periodic gaps](PHASE_GAPS.md) extend the moving case to odd launches. Keep `make phase-gaps-check` and the [false winner at phase 10](../phase-gaps.html). The schedule cursor matters even when two boundaries have four matching successors.

[Finite traces and offline scheduling](FINITE_SCHEDULE.md) cover exact gap counts, direct C++ replay and a minimax search over 4,224 scenarios. Keep `make finite-check` and the phase-zero delayed counterexample in the [planner](../phase-gaps.html#finite).

[First-job feedback](FEEDBACK.md) uses one quantized duration and a commit counter. Keep the 894-to-896 [bin crossing](../phase-gaps.html#feedback), the fixed-plan win and the bin 110 lower bound in `make pause-feedback-check`.

[Paired observations](PAIRED_PAUSE.md) reserve job three for lookup. Keep the 98 reachable pairs, 35,990-code round trip and bin (110, 115) lower bound in `make paired-pause-check`. The second reading reduces mean excess but leaves the worst case unchanged.

[Calendar transfer](PAUSE_TRANSFER.md) tests two 36-byte policies. Preserve the stationary peak, the bin (13, 57) impossibility check and the job 19 to 20 deadline boundary in `make pause-transfer-check`.

[Mid-batch changes](CALENDAR_SWITCH.md) cover all 63 internal cuts in both directions. Preserve the same-reading pair at phase 2,016, the 150-clock same-deadline bound and the job 49 divergence in `make calendar-switch-check`.

[Revising a schedule](PAUSE_REVISION.md) covers one noisy reading with a locked prefix. Preserve the job 15 result at phase 2,016, the job 21 lookup penalty and the phase 2,015 failure in `make pause-revision-check`.

[Launch uncertainty](LAUNCH_WINDOW.md) pools three launches and checks all 228 distinct job 3 states. Keep the original counterexample, the 572-clock window peak and the 1,704-clock transfer failure in `make launch-window-check`.

[Pause tradeoffs](PAUSE_FRONTIER.md) resolve the job 18 question with no early pauses. Keep the identical-report lower bounds and all seven width-16 points in `make pause-frontier-check`. A local limit of 587 forces a full-period peak of at least 1,704 clocks. At 588 the optimum drops to 1,350.

[One bit of history](PAUSE_HISTORY.md) separates some job 18 collisions. Retain the 1,280-clock lower bound, the 82-clock compression penalty at a tighter limit, both missing-report paths and the 750-clock reverse-order failure in `make pause-history-check`.

[Observation timing](SAMPLE_TIME.md) separates the deadline penalty from indistinguishable observations. Preserve the job 6 lower bound, the job 11 one-bit peaks of 588 and 1,288 and the two-switch failure at 1,116 in `make sample-time-check`.

[Late feedback](LATE_FEEDBACK.md) gives tight fixed and two-stage peaks of 858 and 732 for the 990 late switches at phase 2,017. Preserve the pair certificate, the missing-report rows and the 1,072 early-switch failure in `make late-feedback-check`.

[Conditional feedback](CAUSAL_FEEDBACK.md) reaches 710 with four revised keys. Preserve the five-future certificate, conditional reading deadlines, missing reports and full phase sweep in `make late-feedback-check`.

[Unseen reports](FALLBACK.md) reach a tight 1,570-clock peak with 17 changed keys and two rules. Keep the seven-future map, the phase-996 penalty and the unchanged 710 and 1,188 peaks in `make late-feedback-check`.

[One timing bit](WINDOW_PAIR.md) covers early and late switches across 2,112 phases. Preserve the identical-report pair, the +4 clock failure and the full sweep in `make late-feedback-check`. The worst early excess is 1,524 and the late peak remains 1,570.

[Timestamp margin](TIMESTAMP_MARGIN.md) covers a wrapping 16-bit counter. A shared interval measured from completion 3 to 35 tolerates ±5 clocks of difference error with a 1,570 peak and no losses against the guard. Twelve batches exclude ±6 under the stated restrictions. Keep the endpoint, rollover and missing-read checks in `make late-feedback-check`.

[Late read](LATE_READ.md) widens all differences to ±4 clocks in a separate mode. The 51st completion can revise the last pause without changing past decisions. The sweep preserves the 1,570 peak and finds 4,914 losses against the guard at fixed keys. Keep the eleven-batch certificate and the missing-read comparison in `make late-feedback-check`.

[Read channel](READ_CHANNEL.md) shares the job 39 timestamp and models response latency and backpressure. All 12,197 requests meet a 3,548-clock bound. The earliest missed benefit occurs at age 3,557. A one-clock launch stall can add 288 clocks despite unchanged arithmetic. Keep the independent sweep and both full flight replays in `make read-channel-check`.

[Timer FIFO](TIMER_FIFO.md) preserves offered words across client resets. Slot ownership rejects old replies even when the tag wraps. Keep the 336-clock failure, simultaneous removal and reuse, and the deadline tie in `make timer-fifo-check`. The current queue connects by trace replay.

[Registered timer](REGISTERED_TIMER.md) connects a clock-stepped output register directly to the pause controller. Preserve the one-slot cancellation witness and 906 matched-capacity comparisons in `make registered-timer-check`.

## Verified milestone — multiplier input activity

[Operand isolation](OPERAND_ISOLATION.md) runs three policies in the signed C++ mesh. Preserve the 576 → 1,024 clamp counterexample and the Hold enable cost in `make isolation-check`. The [pin inspector](../operand-isolation.html) follows links and accumulation across bubbles, stalls and reset.

## Verified milestone — input retention between tiles

[Tile boundaries](TILE_CARRY.md) couples the Hold datapath to the multi-tile memory schedule. Preserve the two-tile 20 → 18 total and 5 → 8 maximum sample, the boundary reset and the 48 settings in `make tile-carry-check`. The [comparison](../tile-carry.html) separates control edges from data transitions.

## Verified milestone — ready/valid restart and pin visibility

[Stream pin checks](STREAM_PINS.md) sample the shared port and the working mesh through every load, drain, store and reset. Preserve the 91 blocked-clock fault injections and the [43-clock divergence](../stream-pins.html) in `make stream-pins-check`.

[Split writes](PIN_BUS.md) now cover both arbitration modes through 930 reset positions, including 42 cuts with two held offers and an incomplete word. Preserve `make pin-bus-check` and the single-port regressions.

[Replacement replay](BYTE_REPLAY.md) now checks both jobs through explicit commit, including a reset on the commit edge. Keep the five offline cases and `make byte-replay-check`. The temporary fault changed stored values in 300 comparisons and reused equal bytes in 12.

[Sink source tracking](BYTE_REPLAY.md#source-tracking) pairs each selected byte with its generation, acceptance clock, tile and offset. The 774 paired runs cover equal prefixes and exact retries. Preserve the original store triples and the 106/112 detection window.

[Producer offer tracking](OFFER_SOURCES.md) follows a stalled beat from packing to cancellation or acceptance. All 542 activated selections in 1,710 injection trials failed at the predicted clock. Only 16 changed the final matrix. Keep both producer and sink checks.

[Accumulator routing and packing](PACKING.md) connects the register selected at retirement to each serialized byte. The independent reference localized 1,314 activated selector faults. The 80-run inspector compares model cycles and simultaneous source demand under five write phases.

[Two output read ports](TWO_PORTS.md) limit collection to two source words per clock. Keeping a split word reduces reads from 13 to 9 in the seven-byte example. Completion improves for 26 of 127 ready patterns. The other 101 tie.

[Output register banks](OUTPUT_BANKS.md) model two single-read banks. Fixed layouts trade wins at a row boundary. Stripe selects the row parity rule at retirement and matches the two-port reference across 762 combinations. A wrong read address is detectable at clock 8 even with equal sums.

[Registered responses](BANK_TIMING.md) separate bank issues from deliveries. On a 4 × 3 result, overlapping requests with returns reduces the always-ready Stripe run from 24 to 20 clocks. The gain disappears under 27 of 127 ready patterns. Return identity detects 15 cancelled faults before any wrong word reaches the packer.

[One-transfer lookahead](PACK_AHEAD.md) reuses the collector while output bytes are held. With output priority it improves 63 of 217 schedules and slows 21. Independent channels remove all 21 regressions on this workload. A reset can cancel six extra reads before a single store is accepted.

[Guarded collection](GUARDED.md) avoids all 21 slowdowns on the two-tile sweep but still slows 14 of 217 four-tile schedules against baseline. The [replay](../guarded.html) shows a single request losing three slots even with the guard.

[Fair arbitration](FAIR_BUS.md) reserves the next read opportunity after a loss. The C++ arbiter and two monitors reach eight states through 60 legal transitions. The [bus replay](../fair-bus.html) shows how the write can pay for that bound. Four-tile completion improves on 63 schedules and regresses on seven.

[Launch-phase bounds](WAIT_BOUNDS.md) use the preceding read slot to decide whether a new write can lose. The C++ state explorer checks 162,432 bounds for cold and steady traffic. The [wait explorer](../wait-bounds.html) compares rotations at fixed slot counts and shows why the tightest deadline can miss the fastest job.

[Minimax scheduling](PHASE_RISK.md) groups launches by the first granted read and prunes strictly worse schedules. The [launch grid](../phase-risk.html) exposes the trade between per-request limits and worst completion time. Across nine mask pairs with two collectors, 274 runs reconstruct 1,210 direct timings.

[Commit backpressure](COMMIT_RISK.md) separates private writes from publication. The [commit replay](../commit-risk.html) exposes a 99-clock estimate that misses a 103-clock launch. Residue classes give the worst launch and exact late counts without materializing the full three-mask grid.

## Verified milestone — reset during commit backpressure

The [receiver replay](../observed.html) compares immediate acceptance with a receiver that must first observe a request. The [independent check](OBSERVED.md) finds a stale permission bit one clock after reset even when all writes, the final matrix and the acceptance time agree. The periodic projection still works for uninterrupted jobs if the search starts one clock later at the correct phase. With the new receiver the best worst case moves from 101 to 103 clocks on the four-tile example.

Next, compare grants and reservation state with external RTL at every clock, including a reset between a denial and its next slot.
## Verified milestone — consumer visibility across replacement

The [retained pin probe](RETAINED_PINS.md) checks every visible word while an update stalls, aborts or commits. In the [replay](../retained.html), the faulty reader exposes a partial update for one clock despite unchanged generation tags. Keep the phase-aligned cold run as a control.

## Verified milestone — a read spanning two publications

The [consumer port](BANK_READER.md) holds a bank from the first valid offer through the last accepted word. The [replay](../bank-reader.html) shows a stalled first offer and a read crossing publication. An isolated selector change breaks eight of 288 paired reads. Preserve the 9,180 allocation checks covering the exact edge when a bank becomes free.

## Verified milestone — output bank reuse under backpressure

[Three sequential jobs](PRODUCER_BANKS.md) run on one C++ clock with a pinned reader. In the [paired sweep](../producer-banks.html) a third bank adds 12 payload bytes and advances final publication by 8–24 clocks in 81 of 189 cases. The other 108 tie. The Python calendar independently derives release, launch and publication. The reader has a separate port.

## Verified milestone — a shared output port

[Output service](OUTPUT_PORT.md) compares write-first arbitration and a protected read opportunity using the same producer and reader jobs. Across 504 paired synthetic runs, fair service advances completion in two, ties in 497 and delays completion in five. The [replay](../output-port.html) includes a reader that outlives publication. A temporary fault loses a protected slot during a mask gap while preserving the final product.

## Verified milestone — store latency through two fair arbiters

The [composed arbitration check](STORE_BOUND.md) explores 30 reachable states and 576 transitions. A persistent store loses at most two eligible opportunities. [Full C++ traces](../store-bound.html) attain the 3G − 1 clock limit for write gaps G from 1 through 32. At G = 64 simultaneous read grants allow just one denial in the example, yet the wait reaches the 127-clock limit for 64-bit masks. A sticky reader priority fault violates the deadline without changing the product.

## Verified milestone — first-offer prediction

The [phase and history forecast](STORE_BOUND.md#forecast-at-first-offer) matches 36,771 simulated grants across the short-mask sweep and seeded workloads. With only the masks, total slack falls from 84,200 to 26,400 clocks on the short sweep. The [paired replay](../store-bound.html) shows an earlier byte and later reader with unchanged batch completion. Preserve the two early-grant faults that pass the upper bound.

## Verified milestone — publication under a fixed slot budget

[Stage comparisons](STORE_BOUND.md#from-a-byte-to-a-batch) locate 26 ties at the next job’s first input. The [schedule explorer](../store-bound.html#design) moves a gap-3 publication from 330 to 323 while preserving five publication clocks across the pair. Keep the regression cases where the same pattern costs one clock.

The [workload sweep](STORE_BOUND.md#workload-sweep) checked all 35,960 four-slot masks. Only the baseline avoided all fitting delays. The [offline comparison](../commit-sweep.html) shows why the one-clock allowance saved 12 clocks on the fitting inputs but cost nine on held-out inputs. Keep the baseline.

A [phase counterexample](STORE_BOUND.md#a-one-clock-input-shift-breaks-the-fitted-cap) isolates one factor. Shifting only input availability by a clock turns a fitted one-clock allowance into a nine-clock delay. The [first-read bound](STORE_BOUND.md#preserving-first-reads) explains a 129-clock regression at input period 64. The [phase replay](../phase-guard.html) compares 34-byte and 1,029-byte schedule tables on 2,240 profiled inputs. Preserving first reads avoids slowdowns on those cases. The savings exclude lookup costs.

The [phase error comparison](STORE_BOUND.md#when-the-phase-estimate-is-wrong) adds 316 bytes to cover both neighboring phases. It removes the observed 108-clock worst delay at a −1 index error. The phase remains constant during each run.

The [byte-port model](STORE_BOUND.md#schedule-lookup-latency) and [lookup replay](../slot-rom.html) charge for the packed schedule table. Reserving only free slots matches dedicated lookup on the 2,240 stable cases, including four fallbacks. When the actual phase changes after the first job, 44 of 624 comparisons finish later. A timely decision alone cannot prevent that error.

## Verified milestone — terminal publication

The [terminal gate](TAIL.md) preserves both earlier publications and needs no phase estimate. On the [610-clock example](../tail.html) it finishes at 608, 609 or 610 for zero through two clocks of decision delay. The gate checks cover 320 traces including recovery. An independent following request loses up to eight clocks in the recovery interval.

## Verified milestone — two batches on one clock

The [paired stream probe](TAIL.md#two-batches-on-one-clock) carries recovery through a second cold batch. [Replay the 410 to 426 failure](../batch-recovery.html). Across 10,584 synthetic pairs, using the minimum input spacing prevented all 111 observed slowdowns at a cost of 2,376 clocks of aggregate savings. The guard assumes a scalar first product in batch B.

[Matrix launch](TAIL.md#matrix-launch-under-stalls) reproduces 642 → 658 even after grid recovery. Protecting the first multi-tile read left 0 of 14,400 pairs slower including reader drain, with 16,424 net clocks saved. Keep both [witnesses](../batch-recovery.html#shape) and `make shape-recovery-check`.

[Reader completion](TAIL.md#when-the-reader-finishes-last) exposes 165 end-to-end regressions hidden from a producer-only check in 25,200 pairs. Keep the [clock 344 conflict](../batch-recovery.html#drain) and `make drain-check`. The conservative phase and drain check keeps only 1,440 of 42,555 net clocks saved.

[Finite lookahead](TAIL.md#finite-lookahead) recovers 10,968 more simulated clocks than phase + drain without delaying the producer or reader relative to fixed slots in the 25,200-pair sweep. Preserve the [83-clock example](../lookahead.html), clock 336 protected grant and `make lookahead-check`.

[Tile forecast](TAIL.md#tile-forecast) models prefetch and output arbitration through both successor products. C++ checks every predicted data transfer against the selected execution for a single-tile B1. The independent calendar also scores alternative publication clocks. Net savings rise from 12,408 to 44,012 clocks across the same pairs and fall to 26,974 with four clocks of decision delay. [Replay](../tile-forecast.html) a shared denial at 418 and concurrent reads at 419. A separate sparse-write control finds 60 convergences before the first eligible store.

[Decision work](TAIL.md#decision-work) counts grant probes and event visits across all candidates, including rejections. The [budget explorer](../decision-work.html) compares scanning with a precomputed grant index. A cap of 767 indexed units retains every finish-time gain on this sample, although 173 searches still run out of budget. The scan needs 2,977 for the same savings.

[Grant reuse](TAIL.md#grant-reuse) charges construction, key copies and comparisons. The [reuse explorer](../grant-reuse.html) compares three orders and two decision delays. Counting grants once per descriptor uses 45.9% less total modeled work than scanning at zero delay. Building fresh indexes raises total work by 15.1% even though it lowers decision work. These are logical access counts.

[First use](TAIL.md#first-use) brings construction inside the decision limit and checks interrupted builds. The [budget explorer](../lazy-grant.html) shows the tradeoff at zero delay. Deferring fresh indexes reduces unrestricted total work by 51.2%, yet a 512-unit window saves 10,260 fewer clocks. A first-use population count beats first-use indexing on both metrics at that limit.

[Staged grants](TAIL.md#staged-grants) split advance counting from terminal work. The [scheduling lab](../staged-grant.html) compares equal allowances, including resumable prefixes and on-demand successor tables. At 16 advance units, 512 decision units and zero delay, indexing all three channels lowers work by 14.3% versus counts alone. An extra reader table can still forfeit eight clocks.

[Shared table storage](TAIL.md#shared-table-storage) replaces three fixed arrays with a bounded pool. The [allocation lab](../grant-pool.html) compares three fixed priorities, a descriptor rule and a hindsight bound at 193 capacities. On the original sweep, a 57-byte limit with the descriptor rule saves 40,165 clocks. On new widths the rule can allocate a table for an always-open store and lose 48 clocks on one pair.

[Late placement](TAIL.md#late-placement) recovers the 48 clocks, but its three control events can also turn an exact fit into a cutoff. The [grant replay](../late-grant.html) adds 1,200 clustered and irregular pairs. Charging two units instead of one per arithmetic answer reverses the aggregate comparison in all three suites.

[Separate grant costs](TAIL.md#separate-grant-costs) distinguish width-one, open and pulse requests. The [cost lab](../hybrid-grant.html) replays four cases across 64 price combinations. Locking the layout recovers both exact fits but loses 24 clocks on a 16-byte counterexample. Doubling only the pulse cost reverses the comparison on the original suite.

[Pulse reduction](TAIL.md#pulse-reduction) compares bit masking and bounded shift/subtract reduction with optional reuse of a grant timestamp. The [timing lab](../pulse-phase.html) accepts out-of-order requests and replays 21 finish changes. Eight bits per step with reuse saves 712 additional clocks on 25,200 original pairs. At four bits per step one exact fit becomes a 16-clock loss.

The [clocked pulse port](TAIL.md#clocked-pulse-port) models one outstanding query, stalled replies, cancellation and reset. [Replay edge 15](../pulse-port.html) to compare two commit decisions. A direct calendar oracle checks 1,993,824 edges across all phase settings plus separate interruption and randomized traces.

The [paired scheduler](TAIL.md#clocked-pair-replay) now issues real forecast queries to a clocked C++ port. The [deadline replay](../clocked-pair.html) separates controller edges from matrix finish times. Moving from always ready to one acceptance opportunity every four clocks reduces aggregate savings from 37,043 to 35,266 simulated clocks.

The [shared timeline](TAIL.md#forecast-window) charges forecast work against elapsed matrix clocks. The [release replay](../forecast-window.html) shows that 15,693 of 37,043 projected clocks survive with a calibrated hint, immediate release and an always-ready response channel. The model checks actual eligibility before applying a forecast.

[Online history](TAIL.md#online-arm-history) replaces calibration with observations from earlier pairs. [Replay a tag conflict](../arm-history.html) and compare replacement and confirmation policies. Two matching observations suppress all stale searches in the alternating case. In four-pair bursts the same rule loses 878 saved clocks and leaves all 2,099 transition errors.

[Bounded search](TAIL.md#bounded-search) separates candidate order and count from the cost of forecasting a tile fill. [Replay shifted pair 2,872](../bounded-search.html) to see how one grouped grant query misses a deadline. An adaptive rule recovers that case. Across 13,200 synthetic pairs it improves 109 finishes over the byte-wise baseline, including two on a separate 1,200-pair set.

[Retry pruning](TAIL.md#retry-pruning) preserves a 16-clock gain on each of two counterexamples to the one-trial policy. [Move the descriptor arrival](../bounded-search.html#retry) by one clock across the deadline. The pruned and full searches agree on the pair finish for all 1,134 replayed retries. The first stream can still publish later. No adaptive forecast missed an individual plan in this screen. Other response masks and stale contexts remain open.

[Controller replay](BYTE_REPLAY.md#controller-replay) compares 216,108 stream B clocks across the 1,134 retry cases. [Inspect a held operand or a lost read slot](../byte-replay.html#compare) and compare a local CSV. The captures start at the observed launch. Only the B calendar is independently reconstructed in this comparison.

[Handoff and reader release](BYTE_REPLAY.md#handoff-and-reader-release) traces the final A offer through the last reader transfer or B commit, whichever comes later. Of 1,134 selected pairs, 30 still have a live reader after the producer stops. [Move the reader phase](../byte-replay.html#handoff) to study two lost opportunities on a shared output port. The capture checker takes the chosen controller target as an input.

Next, compare a shared port with a dedicated reader using identical calendars and a fixed launch. Count when the extra port shortens completion, when it only changes buffering time and when it has no effect. Report retention in byte-clocks alongside completion and include a case where removing contention changes producer timing. Keep these model costs separate from synthesis results.

## Next experiment — hardware comparison and capture quality

1. Use an external HDL simulator to compare one signed PE, then a small mesh, against both the C++ probe and Python reference. Preserve the [CSV contract](EDGES.md#csv-interface) and attach a witness on divergence. Record tool versions and commands. No RTL results have been obtained.
2. Drive the verified packed stimulus into an external simulation and check the observed stream against both software references. Start with the two-edge example, then all 65 local edges. Include held valid operands, consecutive resets, clipped rectangles, interrupted tiles and signed extremes. Require failures for missing edges and unknown values. Keep the grant explorer as a regression for later integration.
