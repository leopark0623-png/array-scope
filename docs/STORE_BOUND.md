# How long can a store wait?

[Interactive replay](../store-bound.html) · [Python monitor](../examples/store_bound.py) · [Output port policies](OUTPUT_PORT.md)

A store C needs both the operand bus and the output port. An operand fetch I can use the first while a result reader R uses the second. If both arbiters protect a client after it loses an eligible turn, a persistent store can lose **two eligible turns**. The third must succeed. Time with the write mask closed does not spend a turn.

## Bound and assumptions

Start at the first clock with a valid C beat and keep its identity and data stable through acceptance. Use `--pin-bus fair` and `--output-port fair`, three uninterrupted jobs and a nonempty periodic write mask. Let G be the largest distance between successive ones, including wraparound. For example, `10010` has gaps 3 and 2, hence G = 3.

1. The [input arbiter](../src/stream_pins.hpp) and [reader arbiter](../src/sink.hpp) each remember one protected client. Only a successful C transfer can create protection, by displacing an eligible client.
2. Whenever C is eligible but loses, at least one protected client transfers and clears its protection. Both can transfer together. With no C grant in between, the number of protections strictly decreases on each such denial.
3. At most two protections can exist. The first opportunity arrives within G − 1 clocks and each subsequent one within G clocks. Therefore acceptance clock minus first offer clock is at most **3G − 1**. Including the acceptance edge, at most 3G samples are needed.

### The mask lengths also matter

Let H be the larger maximum gap of the I and R masks. Both masks must have at least one open slot per period, and a displaced client must keep its request valid. If C first appears at clock t, any existing protection was created at or before t − 1. Each protected client must take its next open slot, even when C is ineligible. Both protections are therefore gone by the end of t + H − 1 unless C has already succeeded. The next open write slot is at most G clocks later.

Combining the arguments gives **elapsed clocks ≤ min(3G, H + G) − 1**. The probe accepts masks of at most 64 bits, so **127 clocks** is the absolute limit under these assumptions. Specific mask phases can give a shorter wait.

This bounds one offered beat. Gathering, computation, bank allocation, later beats and commit are outside the interval. Reset, withdrawal of a held request, a permanently closed port or a different arbitration policy invalidate these assumptions. No fixed deadline in seconds follows from these simulations.

## A tight example

Select a gap of four in the replay. The two read clients have different service periods. I gets one opportunity every eight clocks and R every four. The producer writes one byte at a time.

| Clock | Event | Protections after the edge |
|---:|---|---|
| 192 | The previous C beat wins against I and R | I and R |
| 193 | The next byte is offered with the mask closed | I and R |
| 196 | R takes the output port | I |
| 200 | I takes the input bus. R also transfers | None |
| 204 | C writes the held byte | R |

The byte waits 11 clocks. Two are eligible denials and nine are closed-mask clocks. At 200 only I has priority. R can also transfer because C is already blocked. Counting both transfers as separate denied writes would double count this edge.

| G | First offer | Acceptance | Elapsed | Eligible denials |
|---:|---:|---:|---:|---:|
| 1 | 65 | 67 | 2 | 2 |
| 4 | 193 | 204 | 11 | 2 |
| 8 | 385 | 408 | 23 | 2 |
| 16 | 769 | 816 | 47 | 2 |
| 32 | 1537 | 1632 | 95 | 2 |
| 64 | 2113 | 2240 | 127 | 1 |

At G = 64 all three masks open together every 64 clocks. The write at 2112 displaces both clients. They transfer together at 2176 and the new byte succeeds at 2240. Just one denial plus 126 closed clocks reaches the absolute limit.

The [generator](../examples/store_bound.py) runs a dedicated-port control to locate a contended store, then aligns the reader request to that clock. Three banks prevent that control read from stalling bank reuse. The shared run uses the same synthetic operands. Every integer G from 1 through 32 attains equality. This family uses an input mask of length 2G, limited to 64 by the probe.

## Reproduce the checks

Use a C++17 compiler, GNU Make, Python 3 and Node.js 18+ in the project directory.

```sh
make store-bound-check
python3 -B examples/store_bound.py
```

- [Reachability](../tests/composed_states.cpp) exercises both production arbiter implementations. It explores all valid and slot combinations from each reachable state, retaining unaccepted offers. The monitor tracks held status and losses separately for each client. It finds 30 reachable states, 576 legal transitions and 36 grant transitions after two lost opportunities. This is the finite arbitration model. Payloads, tile scheduling and memory contents are outside that enumeration.
- [End-to-end tests](../tests/test_store_bound.py) compare the C++ probe with the independent Python event calendar and reader reference. A separate trace monitor reconstructs priorities from prior losses without reading the hardware-model protection bits. Cases include 343 triples of nonempty three-bit masks, 100 seeded jobs, all 33 examples, a pending input at tile drain and deliberately corrupted traces.
- [Fault injection](../tests/store_bound_fault.py) keeps reader priority set after acceptance in a temporary C++ build. The same byte then loses a third turn. The monitor rejects clocks 67, 204 and 1632 for gaps 1, 4 and 32 respectively, even though the middle and final products still match.
- [Replay generation](../tests/store_bound_demo.py) compares embedded events against fresh captures. Pass `--write` to regenerate the page. A Node mock DOM tests its controls. All timing is from the software model. External RTL comparison is pending.

## Forecast at first offer

In the [replay](../store-bound.html), choose gap 32 and switch between the two request clocks. Both runs offer the same byte at clock 1537. The earlier request loses to the preceding store and gains priority. Starting the reader one clock later removes that loss.

| Reader request | Priority at offer | Denied write slots | Byte grant | Reader end | All done |
|---:|---|---|---:|---:|---:|
| 1536 | Input and reader | 1568, 1600 | 1632 | 1728 | 3298 |
| 1537 | Input | None | 1568 | 1792 | 3298 |

At 1568 the input mask is closed. Only a protected reader can block the write. Moving the request advances the byte by 64 clocks and delays the reader by 64. The last of the three jobs still finishes at 3298. At gap 64 even the byte grant stays unchanged because the input independently blocks the same opportunity.

### What information is necessary?

The [forecaster](../examples/store_forecast.py) assumes the same two fair policies, empty state at clock zero, stable requests, and known nonempty periodic masks of up to 64 bits. For a new offer at t, consider each competing client separately.

1. Find its last open mask slot strictly before t. With no such slot or with writes disabled there, the client cannot have priority. A prior protection would have forced service at that slot.
2. If writes were enabled, the client is protected exactly when it was eligible and lost at that slot. The exact mode reads at most two past observations, one per client. The mask-only mode assumes each possible loss occurred.
3. Reserve each protected client's first open slot on or after t. Select the first open write slot outside that set. Two simultaneous reservations block one clock. A reservation on a closed write slot still expires.

The mask-only answer is attainable for the isolated arbiters with arbitrary legal arrivals. Leave the system idle except for a successful write and the corresponding competitor at each required past loss. If the two loss clocks differ, the earlier client has no intervening open slot through the later loss, so it cannot prevent that write. If they coincide, one write displaces both. Keep displaced requests valid. A specific matrix workload can constrain arrivals further.

The prediction scans at most one period per mask lookup and at most three write opportunities. It needs no joint period table. The replay adapter stores only the two latest client observations for prediction and logs the answers separately. It predicts before inspecting the current grant. The existing payload and independent calendar checks still validate the trace.

### Reproduce the comparison

Run `make store-bound-check output-port-check` for the regression and temporary faulty build. Run `python3 -B examples/store_forecast.py` for the paired clocks.

The [tests](../tests/test_store_forecast.py) enumerate reachable arbitration histories for all 1,331 triples of masks of lengths one through three at 12 start clocks each. They also check 260 starts with periods 64, 63 and 61. Separately, the C++ probe executes three synthetic matrix jobs per run. Slack is the sum of predicted clock minus observed grant clock over individual store offers.

| Sample | Offers | Gap bound slack | Mask-only slack | Exact forecast mismatches |
|---|---:|---:|---:|---:|
| All 343 triples of three-bit masks | 31,556 | 84,200 | 26,400 | 0 |
| 100 seeded workloads | 5,215 | 64,283 | 3,261 | 0 |

On the first sample the mask-only bound tightens 25,879 deadlines and matches 18,242 actual grants. The 68.6% decrease in aggregate slack measures prediction quality. The forecaster changes no scheduling decisions.

The [temporary mutation](../tests/output_port_fault.py) erases reader priority during a closed slot. Grants at 196 and 1568 arrive earlier than predicted at 204 and 1632. Both satisfy the upper bound and preserve the checked products. The exact checker rejects both. These are software simulations with synthetic inputs. RTL comparison and physical timing remain open.

## From a byte to a batch

[Trace the stages](../store-bound.html#path) · [Try a different schedule](../store-bound.html#design) · [Scheduler](../examples/commit_schedule.py)

A byte can arrive early and still miss the next opportunity to publish a result. We ran the same two reader starts for each gap from 1 through 32 and for gap 64. With the initial commit mask `00100000`, four of the 33 pairs finish eight clocks earlier when the reader starts one clock later.

| Stage where the measured lead disappears, or outcome | Gaps | Pairs |
|---|---|---:|
| Same byte grant from the start | 64 | 1 |
| Second publication | 2 | 1 |
| First input transfer of job 3 | 6 and 8 through 32 | 26 |
| Third publication | 3 | 1 |
| Earlier batch completion | 1, 4, 5, 7 | 4 |

The reader finishes before job 3 starts in these runs. Three banks avoid a reuse wait. The [independent calendar](../tests/pin_reference.py) checks the complete modeled execution. A separate calculation in `project` starts from the last store of job 2. With observed commit, a store at S permits publication at the first open commit slot at or after S + 2. Job 3 launches one clock after that publication. It must wait for an open input slot.

At gap 32, job 3 launches at 2723 or 2691. Input opportunities occur every 64 clocks. Both launches miss 2688 and catch 2752. The remaining transfers line up. At gap 3, those first input clocks are 276 and 270. The six-clock lead survives through the last writes at 327 and 321. Both earliest publication clocks, 329 and 323, miss slot 322 and reach 330.

The calculation uses the fixed final job, a one-by-one matrix times a one-by-three matrix, one byte per transfer and two tiles. Three initial operand transfers precede two compute clocks. The last B byte can overlap the first eight output bytes. If a write displaces that prefetch, the next input opportunity is reserved. The last tile uses one compute clock and four output bytes. The tests check both the prefetch and the tile boundary. This shortcut assumes the fixture's dimensions, cache, masks, bus policy and lack of remaining reader traffic.

### Can the final wait be removed at a fixed slot budget?

Keep gap 3. Preserve the first two publication times in each run and all three in the original run. Allow exactly one eighth of the slots to be open on average. Minimize the later run's final publication clock for each supported period. Break ties by minimizing the largest circular gap.

| Period | Open positions from zero | Maximum gap | Original finish | Later finish |
|---:|---|---:|---:|---:|
| 8 | 2 | 8 | 330 | 330 |
| 32 | 3, 10, 18, 26 | 9 | 330 | 323 |

Period 32 is the shortest feasible improvement. For periods 8, 16 and 24, the required publications at 74, 274, 266 and 330 already occupy every available opening modulo the period. At period 32, clock 323 lands on position 3. Moving the opening from position 2 to 3 allows immediate publication at the earliest legal edge. The price is one more clock in the worst gap and a longer repeating pattern.

The scheduler turns every required first service at F after arming at A into a mandatory one at F modulo the period and mandatory zeros over [A, F). It tests candidate final clocks in increasing order. A conflict makes the candidate infeasible. For each feasible candidate, cut the circle at a mandatory one and use dynamic programming over the last chosen position and remaining openings. Each step may reach but may never jump over the next required slot. Minimize the maximum of the new gap and the best remaining gap, including the return to the anchor.

**Transfer check.** Applying this one 32-clock pattern unchanged to all 66 runs made three finish seven clocks earlier, 43 tie and 20 finish one clock later. These runs include the design pair and are synthetic. Other gaps can change earlier publication times. The default policy stays unchanged.

### Reproduce

Run `make commit-schedule-check store-bound-check`. The [tests](../tests/test_commit_schedule.py) compare the scheduler with direct subset enumeration on 48 problems through period 32 and check wraparound, impossible masks and invalid inputs. For periods 32 through 64 in steps of eight, a separate greedy check tries a one-clock tighter gap limit. Taking the farthest legal step toward each mandatory opening minimizes the number of openings needed. Each tighter limit exceeds the budget or makes a mandatory interval impassable. The [replay generator](../tests/commit_demo.py) runs all eight period winners on both gap-3 job sequences and checks every producer frame through the final store except the raw free-running commit slot bit. It also compares reader records and products. For other gaps it reruns both schedules and verifies each against its own reference. Regenerate the publication data with `python3 -B tests/commit_demo.py --write`. The byte timeline has a separate generator, `tests/store_bound_demo.py`.

## Workload sweep

**Should the gap-3 improvement replace the default?** Keep the evenly spaced slots. A schedule that saves 12 clocks in aggregate delays 44 of 66 batches. Its total also gets worse on new inputs. Open the [offline comparison](../commit-sweep.html) and choose **No cap** at gap 6 in the first group. The first publication moves from clock 138 to 135, the second from 514 to 519 and the last from 626 to 639. The reader finishes at 324 either way. A small phase change can move the next job past an input opportunity.

### Cost and constraints

Keep four opportunities in every 32 clocks, repeated from clock zero. The baseline opens at 2, 10, 18 and 26. Holding both earlier publications fixed for all 66 fitting cases leaves no freedom. At period 32, clocks 34, 114, 106 and 186 already require all four residues. For every multiple of eight from 8 to 64, the first two publications across these cases require every available slot at the same density.

Instead, let earlier publications move. Bound each **final** clock relative to its own baseline, then minimize the sum of the 66 final clock indices. Ties prefer lower worst delay, smaller maximum circular gap and lexicographically earlier slots, in that order. All runs begin at zero. Using durations instead would add one to each index and leave the differences unchanged. Each input has equal weight.

| Delay cap | Feasible masks | Selected slots | Sum of final clocks | Worst change | Faster / tied / slower |
|---|---:|---|---:|---:|---:|
| 0 | 1 | 2, 10, 18, 26 | 120,308 | 0 | 0 / 66 / 0 |
| +1 | 16 | 3, 11, 18, 27 | 120,296 | +1 | 8 / 14 / 44 |
| None | 35,960 | 7, 15, 22, 31 | 120,258 | +13 | 41 / 0 / 25 |

The fitting set uses write gaps 1 through 32 and 64, with one reader request at first contention and another one clock later in separate runs. The dedicated-port control determines the request clock once per gap. Each candidate receives the same absolute stimulus.

### Frozen schedules on 33 held-out cases

For each gap, move the write opportunity from residue 0 to the last residue, request two clocks after the original control event, make the reader eligible on odd clocks and change the final product from 1×1 by 1×3 to 2×2 by 2×3. Keep all three masks fixed. The baseline sum is 67,538.

| Fitting cap | Total change | Worst change | Faster / tied / slower |
|---|---:|---:|---:|
| +1 | +9 | +1 | 1 / 8 / 24 |
| None | −3 | +5 | 18 / 0 / 15 |

These are synthetic sensitivity checks. The changed factors vary together, so this comparison cannot assign the reversal to a single cause. The cap is a guarantee only on the enumerated fitting cases. Slot density stays fixed. Neither silicon area nor clock frequency was measured.

### A one-clock input shift breaks the fitted cap

After selection, repeat all 66 fitting runs with only the operand grant moved from residue zero to one. The schedule selected under the +1 cap adds 82 clocks in aggregate, ties 16 cases and delays 50. Four delays reach nine clocks at gaps 1 and 3. No choices were refitted. The uncapped schedule adds 102 clocks overall, with 28 faster and 38 slower.

The dashboard starts at gap 1 with a reader request at clock 64. Operands now transfer on odd clocks. A successor can start only **after** publication, so publishing at 35 misses the opportunity at 35. That two-clock input delay also changes arbitration. The middle job finishes storing at 106 and cannot publish at 107 because observed commit requires two clocks from the last store. It waits until 114.

| Event | Baseline | +1 fitting cap |
|---|---:|---:|
| First publication | 34 | 35 |
| Middle job first operand | 35 | 37 |
| Middle job last store | 103 | 106 |
| Middle publication | 106 | 114 |
| Final job first operand | 107 | 115 |
| Final job last store | 126 | 134 |
| Final publication | 130 | 139 |

Run `python3 -B -m unittest discover -s tests -p test_commit_sweep.py -k missed_slot` after building both binaries to reproduce these seven events. This counterexample rules out treating the fitting cap as a general latency bound.

### Verification and reproduction

Run from the project root with a C++17 compiler, Make, Python 3 and Node.js.

```sh
make commit-sweep-check
python3 -B tests/commit_sweep.py
```

- The [Python search](../tests/commit_sweep.py) evaluates 35,960 masks × 66 workloads. Four open slots leave at most 28 consecutive closed clocks. For each possible first publication the independent calendar schedules the second job and reader. It checks that the reader starts after the first publication and finishes before the second. A separate formula for the fixed last job then needs only the second publication clock. This shortcut applies to the fitting fixture.
- The [C++ probe](../tests/commit_batch.cpp) runs the stream model and returns publication clocks, reader release, owner, every product and the delivered words. [Tests](../tests/test_commit_sweep.py) replay every mask on at least one workload. A delay above one eliminates a candidate from both capped searches. Every remaining candidate runs on all 66 cases. This independently establishes both capped results. The uncapped optimum relies on Python enumeration.
- For every move of one baseline slot to a closed slot, compare the predicted events with C++ across all 66 inputs (7,392 comparisons). For the three selected schedules, check all 495 full traces with the separate Python pin and reader references. All readers receive generation zero. The probe checks products against integer matrix multiplication.
- To rebuild the embedded event data, run `python3 -B tests/commit_dashboard.py --write`. The Make target compares those data with a fresh run and exercises all 495 dashboard selections in Node with a mock DOM. This checks event handling without testing browser layout. External RTL comparison remains open.

## Preserving first reads

[Replay the phase sweep](../phase-guard.html) with **Two missed slots**, then **Keep the reads**. The earlier +1 fitting cap can cost 129 clocks when the operand phase changes. A table indexed by write gap and operand phase can avoid every regression in this particular set. Its aggregate saving is about **0.10%** of the baseline total before lookup costs. The main reason to consider it is predictable timing on repeated inputs.

### Where the 129 clocks come from

Use write gap 32, input phase 3 of 64 and reader request 1536. The two schedules share the first job's last store at 640. The baseline opens at slots 2, 10, 18 and 26. The fixed candidate opens at 3, 11, 18 and 27.

| Event | Baseline | Fixed candidate | Change |
|---|---:|---:|---:|
| First result | 642 | 643 | +1 |
| Middle first input | 643 | 707 | +64 |
| Middle last store | 2,496 | 2,560 | +64 |
| Middle result | 2,498 | 2,563 | +65 |
| Final first input | 2,499 | 2,627 | +128 |
| Final last store | 3,008 | 3,136 | +128 |
| Final result | 3,010 | 3,139 | +129 |

The middle job cannot read on the same clock as the first publication. It misses 643. The next job misses both 2,499 and 2,563 relative to baseline. The reader finishes at 1,760 in both runs. Both intervals from first input through last store keep their lengths. In this example the two extra waits at job boundaries explain the effect without any increase in those service intervals.

For a request at clock `t`, let `w(t)` be the wait until the next open input slot, including the current clock. Shifting the request by `d` moves the grant by exactly `d + w(t+d) − w(t)`. Scanning one period gives the exact minimum and maximum for any signed shift. For positive `d` and maximum circular spacing `G`, the grant moves by at least zero and at most `d + G − 1`. The next-slot function is monotone and each wait lies in 0 through `G − 1`. With one grant per 64 clocks the upper limits for shifts of 1 and 65 are 64 and 128. Both are attained above. This bounds a single unopposed first read. Later arbitration still needs separate analysis.

### Choosing a schedule from a profile

Keep the signed three-job fixture, two fair arbiters, observed commit and three banks. Sweep every operand phase of period `min(2 × gap, 64)` at write gaps 1 through 32 and 64. Keep the two original absolute reader request times for each gap. There are 1,120 gap and phase pairs and 2,240 runs per policy.

1. Record the baseline first accepted inputs, last accepted stores, publications and reader interval. The [C++ batch probe](../tests/commit_batch.cpp) exposes these clocks with `--edges`.
2. Try all 280 four-slot masks with maximum circular spacing at most nine in 32 clocks. For each job, find the first open slot at or after its baseline last store plus two.
3. Require the reader request at or after the first publication and its release strictly before the second. Require the first eligible input strictly after each of those publications to equal the recorded next first read. Reject a later final publication.
4. Minimize the group's sum of final publication clocks. Keep the baseline on a tie with baseline. For improving ties prefer smaller maximum spacing, then the lexicographically smallest bit string. Both reader times use the same table entry.

Why the check works here — the first job has identical data timing. Each successor begins with a cold operand request, the masks use absolute clocks, and three banks avoid a wait for a free bank. While that request waits, there is no store to contend with the reader. An unchanged first read and reader interval restore the same service conditions. This lets the next job reuse its recorded last store, one job at a time. The guard is sufficient and deliberately rejects some safe alternatives. It does not cover a two-bank wait, a reset or a changed request pattern.

### Timing and storage trade-off

| Selection | Entries | Distinct masks | Bytes | Total Δ | Faster / tied / slower | Worst Δ |
|---|---:|---:|---:|---:|---|---:|
| Fixed candidate | 1 | 1 | 4 | +4,651 | 124 / 387 / 1,729 | +129 |
| Guarded by gap | 33 | 5 | 34 | −215 | 210 / 2,030 / 0 | 0 |
| Guarded by gap and phase | 1,120 | 47 | 1,029 | −5,061 | 1,337 / 903 / 0 | 0 |

No single guarded mask improves the total across the entire set. The reference sum is 5,073,312 final clock indices. These are independent synthetic runs starting at zero. For the two indexed policies the [encoder](../examples/phase_guard.py) stores one count byte, four bytes per unique mask and densely packed indices in sorted key order. For the larger table that is 1 + 188 + 840 bytes. The fixed candidate needs just a 32-bit word. The byte counts exclude the known key order, selection logic and profiling data. They describe serialized data, with no estimate of hardware area or timing.

**Limits.** The guarded policies replay the same inputs used for selection. They require a stable phase known before launch. Lookup latency and profiling cost are excluded. A single extra clock per run would already exceed the gap-only saving. Keep the default unchanged. The fixed candidate is included to show sensitivity to phase and has no protection on this set.

### Run the comparison

Run `make phase-guard-check` with C++17, Python 3 and Node.js. Run `python3 -B tests/phase_profile.py` for the totals or add `--write` to regenerate the offline data. The [regression suite](../tests/test_phase_guard.py) checks the following.

- Replay all four policies including baseline in C++, decoding both tables before use. Check signed matrix and reader words against Python. For the guarded runs compare every recorded first read, last store, publication, owner and release.
- Independently enumerate all four-slot sets, exclude nine consecutive closed clocks, and test the publication interval between successive operand grants. Check minimum sums at all three grouping levels. The interval test uses the single-slot operand masks in this sweep.
- Check 40 full traces against the independent pin and reader references, including all six worst cases under each policy. Exercise packed index boundaries, malformed inputs and all nonempty grant masks through eight clocks.
- Compare embedded events with fresh C++ results and exercise 6,720 interactive selections in a Node mock DOM. Browser layout and RTL timing remain unverified.

### When the phase estimate is wrong

Now change only the **estimated** phase used to address the table. Define error as estimated minus actual, wrapping at the operand period. Each row below replays the same 2,240 stimuli. An error of −1 at gap 28 and actual phase 35 selects slots 6, 13, 22 and 29. For the original request the final clock moves from 2,666 to 2,774. The first reads shift by 56 and 112 clocks.

The [neighborhood selector](../tests/phase_error.py) evaluates the same mask for every possible actual phase at the estimated index and its two neighbors. It includes both reader times and counts each distinct phase once. At period two the two neighbors coincide. The table now uses 91 masks and seven bits per index, or 1,345 bytes including the count byte.

| Index error | Exact table total Δ | Slower | Worst Δ | Neighborhood total Δ | Slower | Worst Δ |
|---|---:|---:|---:|---:|---:|---:|
| −1 | −3,127 | 275 | +108 | −3,981 | 0 | 0 |
| 0 | −5,061 | 0 | 0 | −4,017 | 0 | 0 |
| +1 | −5,941 | 226 | +60 | −4,011 | 0 | 0 |

With correct estimates the extra protection gives up 1,044 clocks of aggregate savings. At +1 the exact table has the best aggregate result in this comparison yet delays 226 individual batches. The neighborhood table trades 316 additional bytes for avoiding delays within the tested uncertainty set. The conditions include a constant actual phase throughout each batch. The comparison does not establish protection against mid-batch drift or unseen shapes.

After building the probes, run `python3 -B tests/phase_error.py`. The Make target also checks the table sizes, both wrap boundaries and the worst cases at −1 and +1 against full C++ and Python traces.

## Schedule lookup latency

**Can the schedule arrive in time?** The [lookup replay](../slot-rom.html) charges the selector for every byte fetched from the 1,345-byte neighborhood table. Choose **Miss the first read**, then **Use free slots**. Both runs select the same schedule. Delaying input until the sixth byte arrives changes the final clock from 2,978 to 3,106.

### A deadline for the table

The [C++ byte port](../src/slot_rom.hpp) reads one or two index bytes, then four bytes at the decoded dictionary address. The seven-bit index can cross a byte boundary. Clock zero starts the first access. A transfer completed on clock t becomes usable at t + 1. The table size and lookup key are supplied at launch. The model charges for the dependent memory accesses and assumes decoding fits between clocks.

The [stream](../src/stream.hpp) samples the selector at the first armed publication edge, two clocks after the first job's last accepted store. A mask available exactly then is usable. A later lookup is cancelled and the evenly spaced baseline is used for the entire batch. The schedule stays fixed after this decision. This prevents a partial result from changing policy halfway through a wait.

All comparisons use the same absolute operand, write and reader masks. Each of 2,240 synthetic inputs runs with the correct starting phase and the same reader request as in the previous sweep. The fixed baseline requires no lookup. The sum of its final clock indices is 5,073,312. Negative changes mean earlier results.

| Lookup policy | Faster / tied / slower | Total change | Worst change | Fallback |
|---|---:|---:|---:|---:|
| Serial, one clock per byte | 1,089 / 814 / 337 | +12,143 | +128 | 0 |
| Parallel, one clock per byte | 1,213 / 1,027 / 0 | −4,017 | 0 | 0 |
| Free slots only | 1,213 / 1,027 / 0 | −4,017 | 0 | 4 |
| Parallel, 64 clocks per byte | 884 / 1,356 / 0 | −3,096 | 0 | 646 |

- **Serial** holds off operand acceptance. In 560 runs the lookup takes five clocks and in 1,680 runs it takes six. At write gap 31, phase 3, the first opportunity repeats every 62 clocks. A six-clock lookup misses clock 3. The first reads of the three jobs move from 3, 685 and 2,483 to 65, 747 and 2,607. Adding six to the original completion time would hide this failure.
- **Parallel** uses a dedicated byte port during computation. The slow setting stresses the deadline. Partial reads before a timeout count as traffic.
- **Free slots** reserves every operand or write opportunity for the producer, even if it is unused. The selector advances only when both periodic masks are closed. Four gap-one inputs leave no such clocks, so the fallback wins. All four already tied the baseline under parallel lookup. The model assumes the table can use the unreserved bandwidth and reach storage without an extra turnaround. It does not establish that a physical memory supports this arrangement.

### When the phase changes during a batch

The earlier ±1 test varied the estimate while keeping the underlying phase constant. Here the input phase itself changes. Freeze the table, choose using the true initial phase, then shift the operand grants for both successors by one clock modulo the period. Keep the write and reader masks unchanged. The test covers gaps 1 through 12, all phases and both reader requests. Each comparison uses the same transition rule for the fixed baseline and free-slot selector.

| Successor phase shift | Cases | Total change | Slower | Worst change |
|---|---:|---:|---:|---:|
| −1 | 312 | −437 | 20 | +6 |
| +1 | 312 | −391 | 24 | +16 |

**Reproduce the failure.** At gap 6, phase 6, with the later reader request and shift +1, both first results publish at 146. Both middle jobs finish storing at 504. The fixed schedule publishes at 506 and reads at 511. The selected mask (1, 10, 18, 24) publishes at 513 and waits until 523 for input. The final clock moves from 610 to 626. Both readers finish at 336. A timely lookup can still select a poor mask when traffic changes. Keep the default policy unchanged.

### Run and verify

From the project root with C++17, Make, Python 3 and Node.js, run the following commands.

```sh
make slot-rom-check
python3 -B tests/slot_rom.py
```

The [driver](../tests/slot_rom.py) tracks addresses, byte completion clocks, decision edge, selected mask, first inputs, stores, publications, reader owner and release. It checks all published and delivered words against independent integer products. The [tests](../tests/test_slot_rom.py) reconstruct all serial timings and both sides of the phase-change comparisons with the Python calendar. They also check 24 full reference traces using phase rotation to represent delayed starts, exact deadlines, timeouts and malformed tables. The deadline unit case uses a one-entry dictionary to isolate the four-byte word read.

Run `python3 -B tests/slot_replay.py --write` to regenerate the embedded captures. The Make target checks the saved data and all 8,960 selections in a Node mock DOM. These are model clocks. The selector is enabled only for the dedicated test build. Hardware timing, area, power and browser layout remain unverified.
