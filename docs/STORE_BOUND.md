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
