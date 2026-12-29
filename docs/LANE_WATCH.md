# The right job can still supply the wrong read

[ArrayScope](../README.md) · [Step through the swap](../lane-watch.html) · [Reset interval check](INPUT_WATCH.md)

Two lanes can receive the right numbers from different requests in the same job. The reset interval check accepts both timestamps. Mode 2 checks the grant clock for each physical lane. Mode 3 also follows the lane number assigned at that grant. This matters when two lanes issue together.

## Reproduce

Run from the extracted project with a C++17 compiler, Make, Python 3.10+ and Node.js 18+.

```sh
make lane-watch-check
printf '3 3 3 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1\n' | build/flight \
  --resume 1 --trace 1 --order snake --size 3 --banks 2 --copy-width 2 \
  --bandwidth 2 --response elastic --response-ready 101 --reset-at 0 \
  --return-path tagged --latency 1 --check-inputs 3 --inspect 1 --tap 1
```

The single-job command retries the same matrices after reset. Expect seven advances, 18 valid inputs, six issue slots, no mismatch and nine outputs equal to 3. Use `--check-inputs 2` to compare timestamps alone. Omit both inspection flags to run the online check without retaining a mesh snapshot on each edge.

[The experiment](../examples/lane_watch.py) uses two copies of the same job in replacement mode, adding a final commit clock. It compiles a temporary faulty controller, checks the results against a separate Python reconstruction and compares the HTML data with fresh traces. Run `python3 -B examples/lane_watch.py --write` to refresh the embedded captures after a deliberate change.

## Follow one conflict

Start the offline demo with Elastic, 101 and Same bank. At the second diagonal A0 requests offset 1 and A1 requests offset 3. Both map to bank 1 under offset modulo 2. B has a separate pair of banks.

| Clock | Observed event | A0 and A1 after acceptance |
|---:|---|---|
| 12 | Grant A0 while the first diagonal advances | empty, empty |
| 13 | Response 12 is held | empty, empty |
| 14 | Accept 12 and grant A1 | 12, empty |
| 15 | Accept 14 and consume both lanes | 12, 14 expected |

The injected selector swaps the value and attached labels of the two operands while leaving each destination's reduction index in place. The mesh sees 14, 12. The first witness names clock 15, lane 0, expected issue 12 and observed issue 14. Both values are 1. Neither the product nor the bus trace changes.

Switch to Separate banks. Adding floor(offset / 2) before taking the bank modulus maps offset 3 to bank 0. Both A lanes now issue at 12. B still splits across two rounds, so the advance stays at 15. The swapped A values and timestamps are identical. Mode 2 passes. Mode 3 records `lane=0` and `source_lane=1` with `expected_issue=issued=12`. The second mismatched lane brings `lane_errors` and `bad_lanes` to 2, with zero `source_errors` and `data_errors`.

## How the check works

[Stream](../src/stream.hpp) notifies [InputWatch](../src/input_watch.hpp) at each grant, live response acceptance and mesh advance. One signed 32-bit slot per lane holds −1 for empty, −(t+2) for an outstanding grant at t, or t after acceptance. The packet's issue clock must match the pending grant. A held response makes no change. Reset clears both pending and accepted state. An obsolete return never fills a lane. Sampling precedes elastic refill so a new grant can reuse the same lane on the same edge.

[Python](../verify/input_watch.py) builds the expected wavefront from the matrices. It validates port ordering and gathers accepted responses until the next advance. It checks every observed issue and the online summary, including the first mismatch. Both checks rely on the simulated grant interface and on labels following their data. Neither independently verifies physical wiring.

Mode 3 stamps the token at grant, before it enters the return path. Physical lanes are numbered 0 through d−1 for A and d through 2d−1 for B. A tap exports `source_lanes` with −1 on inactive pins and holds. On each advance the checker compares the label with the destination. It counts bad lane samples once even when several checks fail together. The first witness includes the observed source. Python reconstructs the expected lane set from accepted responses and the job, then checks all three counters and the first witness.

| Array side | Mode 1 issue table | Modes 2 and 3 slots | Table payload | ID bits per valid operand |
|---:|---:|---:|---:|---:|
| 3 | 0 | 6 | 24 bytes | 3 |
| 8 | 0 | 16 | 64 bytes | 4 |
| 16 | 0 | 32 | 128 bytes | 5 |

The table counts only 2d signed 32-bit slots. An encoded lane ID needs ceil(log₂(2d)) bits with a separate valid signal. The C++ flight build uses a 32-bit field per token in every mode, with −1 for absence. Only mode 3 populates that field. The table excludes vector metadata, witnesses, matrices and trace buffers. These are storage estimates and software field widths. No hardware area or timing has been measured.

## Evidence and limits

The sweep covers square sides 2–5, both operand sides, two bank mappings, serial and elastic returns, three ready patterns and two latency sequences. Each row below counts runs that raised an alarm. Both modes check the reduction index and value in addition to their labels.

| All-one matrices, bytes and labels move | Runs | Mode 1 | Mode 2 | Mode 3 |
|---|---:|---:|---:|---:|
| Different issue clocks | 96 | 0 | 96 | 96 |
| Same issue clock | 96 | 0 | 0 | 96 |

Clean mode 2 and 3 controls pass on all 192 schedules. Every detected swap affects two lanes at the first bad advance. Four signed controls with distinct values also exercise overlapping errors. [Direct tests](../tests/lane_watch.cpp) cover opposite ports with the same local index and reject duplicate grants, early acceptance and incomplete deliveries. [Trace regressions](../tests/test_lane_watch.py) cover reset on every edge of four schedules, held responses, clipped tiles, signed extremes and tampered captures.

### What if the labels stay on the right pins?

Select **Bytes only**. When both bytes are 1, the full JSON is identical to the clean run in all 192 cases. No downstream check of these signals can distinguish the two executions.

Select **Bytes only · probe**. With zero-based indices, set A[i,q] = i+1 and B[q,j] = j+1. The clean output is d(i+1)(j+1). At the second advance, swapping A0 and A1 adds j+1 to the first output row and subtracts it from the second. Swapping B0 and B1 changes the first two columns by ±(i+1). The demo shows C[0,0] moving from 3 to 4. All 192 repeated byte swaps now trigger the value check, with zero label errors. The test verifies the entire faulty matrix and checks that issue and advance clocks stay fixed.

This probe needs a reproducible fault. Equal bytes on different ports or a transient that disappears on replay may escape it. The injection targets the first two active inputs of one side on the second diagonal. The monitor requires a single credit, one scheduled reset and unstaged snake order. Checking origin at consumption cannot rule out an earlier timing fault or prove correct physical routing.

## Can a final matrix certify a swap test?

[Open the corner comparison](../lane-watch.html#corner) after extracting the project. Choose **2 × 2 · q = 0**, **Elastic · 101**, then change the extension. The tables are recorded C++ results. Reproduce them with `make corner-check` from the project directory.

The job multiplies a 3 × 2 matrix by a 2 × 3 matrix on a 2 × 2 array. Each row of A holds its one-based row number and each column of B holds its negative one-based column number. The bottom-right tile has only one active output. At clock 59 the injected selector exchanges 3 and −3 at that tile's input. The checker reports two bad bytes. The output at C[2,2] stays −18 because swapping factors in one product leaves it unchanged.

Adding a column of zeros to B costs 15 extra clocks but multiplies the swapped A input by zero. With a column of ones, C[2,3] changes from 6 to 0. With a column of −4, C[2,3] changes from −24 to 0. Both extensions leave every original output unchanged. **Inspect the extra output before cropping the result.**

### Count every eligible swap

The [experiment](../examples/corner.py) builds a temporary copy of the C++ model. It swaps only two value bytes on one advance, preserving the reduction indices, issue clocks and lane labels. Each injected run must execute exactly one swap. A separate [Python calculation](../verify/swap.py) enumerates pairs without consulting the trace. For local positions u and v, the valid diagonals overlap for max(0, K − |u − v|) advances. The program requires exact agreement with all active pairs seen at the pins.

The reference edits copies of the affected tile's operands and recomputes the product differences. At the intersection of a changed row and column, both modifications apply to the same multiplication if their reduction indices match. Computing the two differences independently and adding them would miss the cross term. Every run checks the full matrix, boundary trace, first alarm, counters and schedule costs against predictions or its clean control.

| Synthetic pattern | Injections | Identical bytes | Unequal bytes, same matrix | Matrix changed |
|---|---:|---:|---:|---:|
| Positive A and B | 212 | 56 | 0 | 156 |
| Positive A, negative B | 212 | 0 | 14 | 198 |
| Add a zero column to negative B | 264 | 0 | 14 | 250 |
| Add a +1 column instead | 264 | 8 | 0 | 256 |
| Add a −(d+2) column instead | 264 | 0 | 0 | 264 |
| Add a +1 row to A instead | 264 | 0 | 0 | 264 |
| Mixed signed extremes and zeros | 42 | 4 | 6 | 32 |

The first six rows use (array side d, reduction length K) of (2,2), (3,3) and (4,2), with d+1 original rows and columns. The last row uses a separate 3 × 3 by 3 × 2 control on side 2. Each pattern runs under both schedules below. Every unequal swap produces two value errors on its injected clock. Equal swaps reproduce the full clean JSON.

The 70 interactive captures follow the same 14 corner sites across five shapes. The nonzero extensions expose all 14 original corner faults. An extension also creates new injection sites. For example, a +1 column can now swap with a +1 input from A in the upper-right tile. The negative column avoids those eight collisions at the same simulated cost.

### Compare the cost of one run

| d | K | Schedule | Original clocks | Extra +1 row | Extra negative column | Read bytes, original → extended | Write bytes, original → extended |
|---:|---:|---|---:|---:|---:|---:|---:|
| 2 | 2 | Elastic | 89 | 100 | 104 | 16 → 18 | 36 → 48 |
| 3 | 3 | Elastic | 229 | 254 | 247 | 33 → 36 | 64 → 80 |
| 4 | 2 | Elastic | 159 | 180 | 180 | 28 → 30 | 100 → 120 |
| 2 | 2 | Serial | 117 | 125 | 129 | 16 → 18 | 36 → 48 |
| 3 | 3 | Serial | 269 | 305 | 285 | 33 → 36 | 64 → 80 |
| 4 | 2 | Serial | 217 | 241 | 249 | 28 → 30 | 100 → 120 |

Both schedules use two banks per side, one credit, snake ordering, a reset at clock zero and an identical replacement job. Elastic uses tagged returns, ready 101 and latencies 1,1,5. Serial uses drain, ready 0001, latencies 3,1,6, explicit stalls, read ready 101 and write ready 01. These are two workload profiles. Several settings change together, so compare extensions within a row. The cheaper extension depends on the schedule and dimensions even with identical byte totals.

Changing the matrix shape moves the injection clock. Replay targets a logical site by tile, diagonal and lanes. This assumes a repeatable fault. The counts cover single swaps at the mesh input under the specified patterns only. They exclude simultaneous faults, physical wiring, RTL and measured hardware performance.

## Planning with an unknown phase

The [planner](../corner_plan.py) chooses between the two signed corner tests above without generating a matrix or consuming a trace. Each starts from a (d + 1) × K by K × (d + 1) multiply. Add a row of ones to A or a negative column to B and check the enlarged output. The [offline view](../lane-watch.html#planner) uses 112 precomputed pairs. Run these commands from the project root for custom profiles and regression.

```sh
python3 corner_plan.py 2 1 --mode serial --response 0001 --latency 3,1,6 --read 101 --write 01 --stalls
python3 corner_plan.py 2 3 --response 10001 --latency 7,1,2,9 --read 10 --write 001 --commit 01 --stalls
make corner-plan-check
```

### What does a deadline buy?

The first example issues eight packets in either test. Rotate only the response-ready bits to the left. One rotation applies to the entire job. The other schedules stay anchored at clock zero.

| Ready bits | Row clocks | Column clocks | Faster |
| --- | ---: | ---: | --- |
| 0001 | 99 | 101 | Row |
| 0010 | 97 | 91 | Column |
| 0100 | 93 | 95 | Row |
| 1000 | 91 | 85 | Column |

For a 100-clock deadline, compare each column's maximum. The row finishes by clock count 99 in every case. For the smallest worst penalty, first subtract the faster time on each line from both times. The row can lose six clocks, the column only two. This second objective is minimax regret. It permits missing the deadline.

### Why can fewer packets take longer?

In the second example at phase zero, the row issues 24 packets and the column issues 20. The first tile ends together. The next store needs twice as many beats for the wider column test. By then the two runs reach different slots in the periodic latency pattern. Each entry below gives exclusive end times for load, mesh including waits, and store, in that order.

| Snake tile | Row | Column |
| --- | --- | --- |
| Upper left | 13 / 52 / 75 | 13 / 52 / 75 |
| Upper right | 79 / 120 / 132 | 81 / 121 / 144 |
| Lower right | 137 / 171 / 183 | 147 / 190 / 201 |
| Lower left | 189 / 221 / 243 | 207 / 250 / 261 |
| After commit | 244 | 262 |

At each mesh step, adjacent active A addresses differ by K − 1 and adjacent B addresses by 1 − tile width. Odd strides alternate banks. Even strides put the active lanes of a panel in one bank. The busiest bank across both panels determines the packet count. A sorted list of ready slots lets the planner jump to the next legal transfer by binary search, skipping whole periods for long bursts. Latency is indexed by the absolute issue clock. An elastic return can free the credit for a new grant on the same clock. Serial grants wait until the next clock. Explicit holds and drain steps break the overlap.

### Evidence and scope

[Regression source](../examples/plan_check.py) crosses d = 2…6 and K = 1…6 with four profiles and all rotations of response masks 101, 0001, 10001 and 0110. Across 960 synthetic C++ executions the estimator matched every grant, accepted response, mesh advance, tile boundary, packet count and completion time. The checker also compares each matrix with direct multiplication and checks the input monitor. A separate algebraic check predicts observable output changes at 7,502 swap sites. These 960 timing runs use clean operands.

Of 480 pairs, 44 tied on time, 277 had equal packet counts but different times and 19 took longer with fewer packets. In 56 of 120 groups the faster test flipped with phase. In 13 groups the two objectives strictly disagreed.

| Decision made before observing phase | Sum of worst extra clocks across 120 groups |
| --- | ---: |
| Always row | 1,758 |
| Always column | 795 |
| Assume phase zero, break ties toward column | 651 |
| Minimize worst extra clocks per group | 427 |

Each group contributes its own largest loss against a phase-aware choice. The 34.4% decrease from 651 to 427 describes that score only. Actual runtime depends on the phase distribution.

The estimator supports d = 2…16 and K = 1…64. It assumes a reset on clock zero, identical replacement data, snake traversal, two cached panels, two banks per operand, a two-byte port, one response credit and no skew, staging or split words. [Tests](../tests/test_corner_plan.py) include endpoints and twelve seeded profiles outside the sweep. Arbitrary changes to latency or phase during a run invalidate the bound. Large predictions may exceed the simulator trace limit. All numbers describe a software model. Hardware timing and RTL equivalence remain open.

## Paying for observations

A test controller can use the first few response-ready bits to choose when to start. Waiting costs time and also changes which memory slots the job reaches. The [decision explorer](../ready.html) lets you choose each possible observation and see the remaining phases, launch costs and worst-case guarantee.

### Reproduce the experiment

From the project root with Python 3.10+, a C++17 compiler, Make and Node.js, run the following commands.

```sh
python3 ready_plan.py 4 5 --budget 3 --response 10001 --latency 7,1,2,9 --read 10 --write 001 --commit 01 --stalls
python3 ready_plan.py 3 2 --budget 3 --response 10001 --latency 7,1,2,9 --read 10 --write 001 --commit 01 --stalls
make ready-plan-check
```

The first command produces a policy with two launch times. Reset owns clock 0. Sample on clock 1. On a zero, launch the column test on clock 2. On a one, wait through clock 2 and launch the column test on clock 3 regardless of that second bit. Launch permits the first read request. A blocked port can still defer acceptance.

| Response mask from clock 0 | Observed prefix | Immediate column | Column after two samples | Adaptive completion |
| --- | --- | ---: | ---: | ---: |
| 10001 | 0 | 590 | 590 | 590 |
| 00011 | 0 | 592 | 608 | 592 |
| 00110 | 0 | 578 | 632 | 578 |
| 01100 | 11 | 596 | 580 | 580 |
| 11000 | 10 | 620 | 604 | 604 |

The read mask is 10. After reset the port already blocks the first read on clock 1. The first sample fits in that gap. A second sample skips the available slot on clock 2. For mask 00110 that raises completion time by 54 clocks. For 11000 the later grant aligns better with the latency and response schedules and saves 16 clocks. The second command changes the choice as well as the start time. Prefix 10 selects the row, while 0 and 11 select the column.

### How the policy works

The [Python solver](../ready_plan.py) enumerates cyclic shifts of one known periodic response mask. All other schedules have known phase. At each observed prefix, only rotations consistent with every bit remain. For each launch action, take the largest elapsed completion time across that group. Waiting costs the larger of the two child bounds, ignoring impossible bits. The [timing model](../corner_plan.py) starts transfers at absolute clock 1 + prefix length, so those clocks are already included. Choose the smallest bound. Ties favor launching now, then the row. A single remaining phase can still benefit from waiting.

There are at most P reachable groups at each depth for P phases. For budget B, the solver evaluates at most 2P(B + 1) job schedules before pruning and the deployed decision needs at most B bits. The experiment minimizes worst total elapsed clocks. It makes no assumption about how frequently a phase occurs.

### Independent check and controls

The flight build accepts `--sample-ready N` for 0 through 64 clocks with a monitored replacement at reset 0 and registered responses. A sample is an idle transfer with a separate `sample_ready` field. The C++ model keeps its absolute clock throughout. The Python controller is evaluated offline against the resulting traces. It does not control live hardware.

The [checker](../examples/ready_check.py) uses the same 120 groups as the timing planner. It runs both extensions with delays 0 through 3 under every rotation, checking the output matrix, sampled bits, absence of traffic during sampling, packet grants and acceptances, mesh advances and tile boundaries. It then enumerates every assignment of stopping times to rotations using the observed C++ bits. If one rotation stops after a prefix, every rotation with that prefix must stop there and use the same test. This independent search recovers the same adaptive bounds in all groups.

| Allowed decision | Sum of 120 worst completion times (clocks) | Groups improved over preceding control |
| --- | ---: | ---: |
| Select a test and start immediately | 48,926 | — |
| Choose a constant delay and test without sampling | 48,831 | 17 |
| Choose a fixed sample count, then select a test | 48,771 | 14 |
| Stop early based on observed bits | 48,713 | 10 |

Across **3,840 C++ runs**, adaptive sampling improved 36 groups over immediate launch, by at most 24 clocks per group. Forcing three samples raised the sum to 49,294 and made 77 groups worse than immediate launch. Each row aggregates separate worst cases. No mean latency or device speedup follows from these sums.

The receiver exposes a free-running READY level even while VALID is low. Choosing a test takes zero extra clocks and both test inputs are available. These assumptions need checking before using the policy with a registered selector or a demand-driven port. The [boundary tests](../tests/test_ready_plan.py) include wraparound, long indistinguishable prefixes, seeded profiles, invalid budgets and a detector for reading beyond a decision. RTL timing remains unverified.

## Registered selection

The previous experiment allows an immediate choice after the last sample. Here a register holds that decision for one clock. READY can change during this clock, but the controller cannot observe it. Read, response, write, latency and commit schedules continue in absolute time.

### Try a later grant

Open [selector.html](../selector.html) offline. In the 4 × 4, K = 5 example, choose mask `00110`. The same column test runs under both policies.

| Event | Reused policy | Retuned policy |
| --- | ---: | ---: |
| Bits observed after reset | 0 | 011 |
| Decision clock | 2 | 4 |
| First accepted read | 4 | 6 |
| First bank grant | 43 | 45 |
| First accepted response | 52 | 47 |
| Elapsed clocks for this rotation | 632 | 578 |
| Maximum elapsed clocks across all five rotations | 632 | 608 |

The latency sequence is 7, 1, 2, 9. Grant 43 selects delay 9 and becomes due at 52. Grant 45 selects delay 1 and becomes due at 46. READY is low at 46 and high at 47. Delaying the grant by two clocks advances acceptance by five. The 54-clock improvement for this rotation includes later memory events. Rotation `00011` sets the new 608-clock maximum.

### Reproduce from the project root

Use Python 3.10+, a C++17 compiler, Make and Node.js. The solver prints a table for the flight build. The second command sends both prepared jobs through the same path as the sweep.

```sh
make build/flight
python3 ready_plan.py 4 5 --decision-delay 1 --response 10001 --latency 7,1,2,9 --read 10 --write 001 --commit 01 --stalls
python3 -B - <<'PY'
from dataclasses import replace
from examples.registered_check import PROFILES, plan, replay
p = PROFILES[2]
q = replace(p, response='00110')
for delay in (0, 1):
    tree = plan(4, 5, p, decision_delay=delay).adaptive
    print(tree.program(), replay(4, 5, q, tree, '011', 1))
PY
make selector-check
```

The [planner](../ready_plan.py) optimizes the worst completion time over rotations. It charges the decision delay at each possible stopping point, once per job. Only the sampling edges partition the possible phases. The [C++ selector](../src/launch.hpp) receives one symbol at a time. The old table is `0C,10C,11C`. The new table is `00C,011C,1C`. Each leaf contains the exact observed prefix followed by R for the first job or C for the second. All leaves in this example choose the column. The timing alone changes.

In the flight build, `--launch-tree` uses the two input matrix pairs as candidate jobs under `--replace 1 --reset-at 0`. The driver evaluates the idle prefix before allocating the selected mesh. It then replays reset, observation and decision in the stream with the selected job as both initial and replacement input. The initial job transfers nothing. This works because the environment is periodic and independent of the idle controller. Without a tree, the original replacement interface is unchanged.

- `--decision-delay N` inserts 0 to 64 silent `decide` edges. No read, response, sample or advance occurs there.
- `--valid-only 1` hides idle READY. A waiting controller receives only `x` on each `blind` edge. The Python spelling is `--valid-only`. A single leaf such as `xxR` waits two clocks before choosing the row.
- Tables allow up to 64 leaves and 64 observations per path. Duplicate or overlapping prefixes, illegal symbols, a missing observed branch and combining a tree with fixed `--sample-ready` fail explicitly. A missing branch outside the assumed rotations is allowed until encountered.

### What survives the register?

The [experiment](../examples/registered_check.py) crosses the same 120 groups and 480 phase cases with a three-observation budget. It runs eight fixed launches per phase (four delays and two tests) and six policy replays. The 6,720 synthetic C++ executions check matrices, input integrity, legal observations, grants, acceptances, mesh steps and tile boundaries. An [independent search](../examples/ready_check.py) enumerates stopping times and rejects assignments that make different decisions on indistinguishable histories.

| Strategy | Decision delay | Sum of group maxima in clocks |
| --- | ---: | ---: |
| Test chosen in advance, no wait | 0 | 48,926 |
| Adaptive, zero-delay model | 0 | 48,713 |
| Registered choice without observation | 1 | 49,005 |
| Reuse zero-delay table | 1 | 49,233 |
| Retune with the register | 1 | 48,710 |
| Retune with idle READY hidden | 1 | 48,912 |

Reusing the original table exceeded its zero-delay bound in 43 groups. Retuning improved 56 groups over reuse and tied the rest. Seeing idle READY helped in 31 groups relative to the best fixed wait. Against a preselected test, retuning won 41 groups, tied 61 and lost 18. At 5 × 5 and K = 1, the preselected row takes at most 296 clocks. The best registered schedule needs 308. An implementation with both paths could choose between them only if bypass were available without extra delay.

These sums combine separate worst cases. They do not estimate mean throughput. The model assumes both inputs are prepared and table traversal fits each sampling clock. Periodic READY is masked during idle for the VALID-only control. The experiment does not model a receiver that changes its behavior in response to VALID. Register timing, area and frequency have not been measured or verified in RTL.

## Selector storage

A selector that waits for READY must remember what to do for every prefix it reads. How much time does a smaller ROM cost? Open the [offline comparison](../selector-rom.html) and move from 64 to 65 bits. Each point uses the slowest completion across rotations of the response mask. The optimizer can pick a different program for each budget, but must use one program for every rotation in a group.

### Run the experiment

From the project root, use the existing C++17, Python and Node toolchain.

```sh
make rom-check
python3 -B rom_plan.py 2 2 --response 10001 --latency 7,1,2,9 --read 10 --write 001 --commit 01 --stalls --bits 64
python3 -B rom_plan.py 2 2 --response 10001 --latency 7,1,2,9 --read 10 --write 001 --commit 01 --stalls --bits 64 --dense
```

The example runs two candidate matrix tests on a 2 × 2 array with K = 2. Both extend a 3 × 3 output. R adds a row and C adds a coded column. Clock 0 resets the model. Each branch samples one idle response READY bit, starting at clock 1. A terminal chooses a test and pays one decision clock. Preselection uses neither observation nor decision clocks. Bypass comparisons assume that path is available at no extra cost.

| Path | Terminals | Words × bits | Packed bytes | Worst clocks |
| --- | ---: | ---: | ---: | ---: |
| Preselect C | — | — | — | 194 |
| Split at 64 bits | 6 | 11 × 5 | 7 | 190 |
| Split at 65 bits | 7 | 13 × 5 | 9 | 182 |
| Dense at 64 bits | 7 | 13 × 4 | 7 | 182 |

The seven-terminal rule is `000R,001C,01C,100R,101!,110R,111!`. Two histories never occur under these rotations. They take space and reject if reached. With a two-clock decision delay, retuning instead gives 182 clocks in five terminals (27 dense bits). At three clocks the best worst case is 194, tying preselection. Additional delay can change the phase of later memory service.

### Compile and execute

[rom_plan.py](../rom_plan.py) compares stopping now against splitting the group by the next observed bit. Stopping takes the better worst case of R and C. Splitting adds the terminal counts and takes the larger child time. An empty child contributes one rejection terminal and no timed run. Both operations preserve dominance, so at each prefix we keep only strict improvements as the budget grows. The planner limits the number of observations and terminals separately. Defaults are three and eight. For each layout payload size increases with terminal count, so filtering the resulting choices by bits is exact.

[LaunchRom](../src/launch_rom.hpp) stores a full tree in preorder. For L terminals there are 2L − 1 words. A zero observation moves to the next word. A one skips the left subtree with s terminals, advancing the address by 2s. The two layouts encode the same tree.

* `--launch-rom` uses two opcode bits followed by ceil(log₂ L) bits. Opcode 00 carries s. The other opcodes 01, 10 and 11 mean R, C and reject with zero payload.
* `--dense-rom` uses ceil(log₂(L + 2)) bits. Codes 0, 1 and 2 mean R, C and reject. A branch uses s + 2, with 1 ≤ s < L.

Pass the final binary string from the planner in place of `--launch-tree` in the registered controller, preserving the same inputs, port masks and `--decision-delay`. Supply exact bits without byte padding. The model infers the geometry from the length, packs bytes from the most significant bit and validates every node before launch, including untaken branches. The format supports 1 to 64 terminals and requires observable idle READY. A rejection is an input error. It detects only histories that reach a rejection terminal.

### Evidence and limits

[The independent search](../examples/rom_check.py) tries all subsets of the seven possible branch positions through depth three, rules out disconnected or unobserved branches and enumerates both actions at every reached leaf. It scores 31,920 policies against fixed C++ traces across 120 groups, checking all eight terminal budgets per group. The sweep covers sides 2–6, K from 1–6 and four [port profiles](../examples/plan_check.py). There are 4,800 fixed runs and 724 replays per encoding. Checks cover test choice, output matrix, idle observations, grants, accepted replies, array advances and completion. Run `python3 -B examples/rom_check.py --write` after building flight to refresh the 13 selected examples.

With one decision clock and no bypass, the sum of group maxima is 48,724 clocks for split fields at 64 bits and 48,710 for dense codes. Three groups lose time with split fields. All dense choices match their unconstrained three-sample optimum. These sums do not predict application throughput. The model assumes equal traversal and decode costs for the formats. Bit counts exclude alignment, address registers, decode logic, candidate storage and host objects. Byte counts include final padding only. This experiment provides no synthesis, RTL timing or physical memory result.

## Sharing branches

The [graph explorer](../selector-dag.html) follows the actual response bits used by a launch rule. Pick the 6 × 6 array with K = 2 and change the storage limit from 18 to 24 bits. The objective is minimum worst completion time across cyclic shifts of a known periodic response mask. Every rule pays one decision clock and reads up to three idle READY samples. No free bypass is included.

### Reproduce

```sh
make dag-check
python3 -B dag_plan.py 6 2 --bits 18 --unshared
python3 -B dag_plan.py 6 2 --bits 18
python3 -B dag_plan.py 2 2 --bits 30
```

These commands use the elastic profile with response mask 10001, delays 7, 1, 2, 9, read mask 10, write mask 001, commit mask 01 and stalls enabled. The [planner](../dag_plan.py) prints the exact bit string for the flight argument `--launch-dag`. Use this option in place of the tree option with the two prepared tests, reset at clock zero and `--decision-delay 1`. [The driver](../examples/plan_check.py) constructs the inputs and checks grant, packet acceptance and array advancement times against the timing model.

### Why the order of optimization matters

| 6 × 6, K = 2 | At 18 bits | At 24 bits |
| --- | ---: | ---: |
| Store separate branch occurrences with implicit terminals | 550 | 548 |
| Merge identical branches of the previous tree finalists | 550 | 548 |
| Score each candidate with sharing before pruning | 548 | 548 |

The tree planner keeps one winner per terminal count and discards ties. For 548 clocks it picks `000R,001C,01C,10C,11R`. Swapping the two actions under `00` to `000C,001R` still meets that time. Now both prefixes `00` and `1` need the same decision, C on zero and R on one. Those branches can share a single entry. This removes one of four address pairs. A different tree tie break could find this particular rule by chance.

The [C++ decoder](../src/launch_dag.hpp) assigns 0 to R, 1 to C and 2 to rejection. Branches start at 3. Each pair gives the next address for zero and one, in that order. With N branches, each address uses ceil(log₂(N + 3)) bits. The root is last. A constant program uses a two-bit terminal alone. The decoder infers the layout from the exact bit length, checks every target points backward, rejects unused entries and enforces depth three.

| Address | READY 0 | READY 1 | Encoded pair |
| ---: | ---: | ---: | --- |
| 3 | 1 | 0 | 001000 |
| 4 | 3 | 1 | 011001 |
| 5 | 4 | 3 | 100011 |

With response mask 10001, the first three bits after reset are 000. The addresses are 5, 4, 3, then 1. With mask 01100, bits 11 take the path from 5 to 3 to 0. Both runs take 548 clocks including execution of the selected matrix job.

### A merge that changes the protocol

For the 2 × 2, K = 2 rule, the dense tree takes 52 bits. Implicit terminals with separate branch pairs take 48 bits. Sharing one pair reduces six entries to five and address width from four to three bits, giving **30 bits** at the same 182-clock bound. Under a 30-bit limit the best unshared rule takes 190 clocks.

Node 6 points to node 5 on either bit. Removing node 6 consumes one fewer observation. For history 110, the correct path reaches node 5 after two reads and uses the final zero to choose R. The shortened path sees the second one at node 5 and rejects. [The regression](../tests/test_dag.py) runs both images through flight and also checks a case that silently loses a clock.

### Verification scope

Every bounded graph unfolds into a tree. Merging equal ordered subtrees preserves their number of reads, even when reached at different depths. We require an immediate reject on each missing child. Enumerating all legal unfolded trees and merging identical subtrees therefore covers the minimum size for each such behavior. This argument depends on equal lookup time for every node.

[The independent enumeration](../examples/dag_check.py) uses heap branch masks, structural strings and fixed C++ costs. It checks both layouts at all 55 budgets from 2 through 56 bits. Across 120 groups and 31,920 candidate evaluations, sharing improves at least one budget in three groups. Searching beyond the previous finalists helps in two. The driver runs 3,840 fixed jobs and 829 graph replays. [Separate decoder checks](../examples/dag_probe.py) include 4,116 short bit strings and 31,264 paths through compiled images, including unexpected observations.

The graph occupies a 64-bit host integer in this model. Reported sizes count payload bits only. They exclude decode logic, physical memory granularity and input storage. All examples use synthetic schedules with visible idle READY. Synchronous memory latency, RTL timing and circuit area remain open.

## Lookup timing

A decision table may need another clock to fetch the next branch. During that clock the response mask keeps advancing. A controller compiled for consecutive observations can now encounter a prefix that was unreachable in its original model.

### Reproduce the failure

Run these commands from the project root. Open the [offline explorer](../selector-lookup.html) from the extracted project to change the mask rotation and see the samples.

```sh
make selector-lookup-check
python3 -B dag_plan.py 2 2 --gaps 0
python3 -B dag_plan.py 2 2 --gaps 1
python3 -B dag_plan.py 2 2 --gaps 0,1
```

The default profile rotates the response mask 10001. On rotation 11000, reset occupies clock 0. The next five READY values are 1, 0, 0, 0, 1. The original rule reads 100 and launches the extra row. Reuse that binary image with `--lookup-gap 1` and it reads 101, reaching a reject terminal on clock 5. Flight returns status 2 without a matrix. The [failure driver](../examples/selector_lookup.py) checks this diagnostic on the actual test pair. A rejection has no completion time and invalidates the bound for that strategy.

### Clock contract

* The root is ready at reset. Each branch samples one visible idle READY bit. A fixed gap g inserts g idle `lookup` clocks before the next sample. The option requires `--launch-dag`, accepts 0 through 8 and defaults to 0.
* Zero reads cost zero observation clocks. Otherwise n reads occupy n + (n − 1)g clocks. No lookup follows a terminal. The separate decision delay is one clock in the comparison.
* The host follows the idle prefix before allocating the two candidate jobs. The stream replays these clocks and exposes READY only in `sample` records. Lookup clocks carry no transfers. The model assumes a periodic source independent of VALID.
* The [planner](../dag_plan.py) partitions scenarios only by observed bits. With `--gaps 0,1`, both timings enter the same search. The graph has no timing input. Every branch in one execution uses the same gap.

### What it costs to use one graph

Worst simulated completion across rotations of 10001 with elastic response, delays 7, 1, 2, 9, stalls enabled and read, write and commit masks 10, 001 and 01.

| Array side, K | Original at g=0 | Reused at g=1 | Retuned at g=1 | Joint worst over both |
| --- | ---: | ---: | ---: | ---: |
| 2, 2 | 182 | Reject | 194 | 194 |
| 2, 6 | 310 | 338 | 314 | 322 |
| 4, 5 | 608 | Reject | 608 | 620 |

For side 4 and K = 5, both specialized rules always select C on valid histories. They differ in when they stop reading. The original rejects 010. The slower lookup exposes 010 on two rotations. The retuned rule stops after 01, avoiding that third read. The best joint rule selects C without reading. Equal worst times for the two specialized rules do not imply that one rule attains both.

### Checks and limits

The sweep covers sides 2 through 6, K from 1 through 6 and four [profiles](../examples/plan_check.py). It runs 4,800 fixed C++ controls for both actions at idle lengths 0, 1, 2, 3 and 5. Subsampling the longest control provides the two observed histories. An [independent heap enumeration](../examples/dag_check.py) scores 103,680 candidates across three searches and checks every payload budget from 2 through 56 bits. The explorer shows the unrestricted results within the three-read limit.

Another 2,400 flight runs cover five strategies or timing settings per phase. All 24 rejections occurred under reuse, affecting 11 groups. In 14 additional groups reuse completed but had a worse bound than retuning. For nine groups a common graph cost more than the larger of the two separately optimized bounds. Successful replays check matrix output, idle activity, sample values, packet grants and acceptance, array advances and completion against fixed controls and the Python model.

The timing study models lookup latency. It excludes varying delays within a run, initial table loading, RTL memory inference, synthesis and physical measurements.

## Variable lookup waits

[Open the launch timing explorer](../selector-jitter.html) locally. Select **Miss by four**, then change the waits from 1, 0 to 0, 1. The first program finishes in 216 and 184 clocks respectively. In the second run it stops after two samples, so the last wait never occurs.

### Reproduce the search

```sh
make selector-jitter-check
python3 dag_plan.py 2 3 --serial-example --gaps 0,1
python3 dag_plan.py 2 3 --serial-example --gaps 0,1 --variable
python3 dag_plan.py 2 3 --serial-example --gaps 0,1 --variable --pad 3
python3 dag_plan.py 4 5 --gaps 0,1 --variable --pad 3
```

With fixed waits the planner considers only (0,0) and (1,1). With `--variable` it takes the Cartesian product of the listed waits. All cases in one search share a program and one decision delay. The controller sees READY bits only. The planner knows the set of possible delays but the program cannot branch on the wait or starting phase. The optional `--pad N` searches total decision delays from 1 through N, up to 8. The table retains strict improvements in worst completion time as graph size grows. For equal time prefer fewer bits, then less delay.

For the flight executable, supply `--lookup-gaps 1,0` with `--launch-dag` in place of `--lookup-gap 1`. Each wait is an integer from 0 to 8. Reset is clock 0. For waits a and b the possible read clocks are 1, 2 + a and 3 + a + b. An early terminal skips the remaining reads and waits. No READY samples or transactions occur on lookup or decision clocks. A reached reject terminal reports the observed prefix and last read clock on stderr and returns status 2 without a matrix. A late completion still returns the matrix. The [sweep](../examples/selector_jitter.py) checks elapsed time separately.

### Why one decision clock cannot meet 212

For side 2, K = 3 and serial mask 0110, the fixed program has 18 bits and a worst time of 212 on its two allowed schedules. With waits (1,0) at rotation zero, READY reads 100. The graph chooses the column test and takes 216 clocks. Even a controller that knows this rotation cannot do better with one decision clock and the same stopping points.

| Reads consumed | Last sample clock | Extra row | Extra column |
| ---: | ---: | ---: | ---: |
| 0 | none | 224 | 216 |
| 1 | 1 | 224 | 216 |
| 2 | 3 | 224 | 216 |
| 3 | 4 | 224 | 216 |

The [directed tests](../tests/test_selector_jitter.py) run all eight controls. With a fixed three-clock decision delay, the two-bit program `01` always selects the column test immediately. Its four rotations take 184, 212, 196 and 200 clocks for every wait pair. On rotation zero the first grant moves from clock 11 to 13 compared with immediate column selection and one decision clock. The periodic latency sequence (1,8,2,5,3) changes that packet's latency from 8 to 5. READY accepts it on clock 18 instead of 21. Both runs transfer 20 packets.

### What the bound covers

The [independent enumerator](../examples/dag_check.py) visits branch masks and terminal assignments and scores 247,560 candidate programs using 7,680 fixed C++ controls. Controls cover both jobs at zero through seven idle clocks followed by one decision clock. For each tested cap of 2 through 56 bits the planner must hit the independent optimum for fixed waits, mixed waits and mixed waits with padding. The 5,760 C++ graph replays check all three winning strategies at all four wait pairs on 480 rotations, including the extrapolation of the first strategy. One extrapolation missed its bound. None rejected. Rejection is exercised separately in the negative tests.

Nine of 120 groups improve their mixed bound with padding. Another 19 need fewer graph bits at the same bound. For side 4, K = 5 and mask 10001, the bound drops from 620 to 608 clocks at a cost of 12 bits instead of 2. Rotation 1 with waits (0,0) gets slower, from 592 to 608. The objective minimizes the worst case across rotations. It does not guarantee a speedup on every run.

These results assume the specified periodic service patterns, idle READY visibility, at most three reads and independent waits in {0,1}. The bit count covers the graph image only. Delay control, counters, memory, wiring, clock rate and silicon area are outside the comparison. The numbers come from simulated clocks.

### Stress test outside the search

Keep the 12-bit image `001001011001` and its two decision clocks, then rotate the packet latency pattern independently of READY. The last three rows change a design assumption. Their misses are outside the original guarantee. The directed test compares all 80 graph runs with fixed jobs at matching launch times.

| Latencies in clock order | Worst clocks | Completions over 608 out of 20 |
| --- | ---: | ---: |
| 7, 1, 2, 9 | 608 | 0 |
| 1, 2, 9, 7 | 646 | 12 |
| 2, 9, 7, 1 | 626 | 8 |
| 9, 7, 1, 2 | 652 | 12 |

These are reuse results. A search for a common graph across latency rotations remains open.

## Hidden latency phase

[Explore latency rotations](../selector-phase.html) after extracting the ZIP. Start at **Reduce the worst case** and change the rotation from 3 to 0. The shared rule reduces the maximum over all rotations but gives up 12 clocks on the original rotation.

### Reproduce the experiment

```sh
make selector-phase-check
python3 dag_plan.py 4 5 --variable --gaps 0,1 --pad 3 --latency-phase 0
python3 dag_plan.py 4 5 --variable --gaps 0,1 --pad 3 --latency-phase all
python3 dag_plan.py 4 1 --variable --gaps 0,1 --pad 3 --latency-phase all --bits 4
```

The default rotation is zero. Rotation j shifts the latency sequence to the left by j positions. A packet granted at clock t uses entry (t + j) modulo the sequence length. The rotation stays fixed for that run. READY has its own independent rotation. No packet is issued while the selector reads READY, so its history cannot reveal j.

The planner considers an extra-row test and an extra-column test. They multiply different synthetic matrices with equal output element counts. R produces 6 × 5 and C produces 5 × 6 here. The objective is to finish either valid test as early as possible in the worst case. This experiment does not substitute one output shape for another in an application.

For each group the program can read READY up to three times. Each lookup wait can be zero or one clock. Each program uses one fixed decision delay from one through three clocks. The following strategies have the same per-program bit cap.

- **Reuse** keeps the rotation-zero program and delay.
- **Shared** chooses one program and delay for the entire group. The [planner](../dag_plan.py) evaluates the worst latency rotation for each terminal, READY phase and elapsed time before choosing any branch. Only sampled bits determine the path.
- **Informed** chooses a program and delay separately for each known latency rotation. This gives a lower bound on the shared worst time. It assumes free knowledge of rotation and excludes the cost of storing multiple programs.

### Follow one packet

For K = 5 and READY mask 10001, the first program uses 12 bits and a two-clock decision delay. The shared two-bit program selects C without reading READY and uses one decision clock.

| Latency pattern | Reuse | Shared | Informed |
| --- | ---: | ---: | ---: |
| 7, 1, 2, 9 | 608 | 620 | 608 |
| 1, 2, 9, 7 | 646 | 622 | 622 |
| 2, 9, 7, 1 | 626 | 626 | 610 |
| 9, 7, 1, 2 | 652 | 628 | 628 |
| Worst | 652 | 628 | 628 |

Each entry maximizes over all five READY rotations and four wait pairs. On the last row of inputs, take READY 00011 and waits (0,0). Both programs choose C. Reuse grants its first packet on clock 45 and accepts it on 53. Shared grants on 41 and accepts on 48. The two complete in 652 and 592 clocks on this specific input. Other inputs bring the shared maximum to 628.

The informed and shared bounds coincide here. For the serial 0110 example at K = 4 they differ by eight clocks. Reuse takes up to 412, shared 404 and informed 396. The **When knowing helps** preset shows this case.

### Check the scope of the result

The [sweep](../examples/selector_phase.py) covers a 4 × 4 array, K from 1 to 6 and four [profiles](../examples/plan_check.py). Its 5,856 fixed C++ controls cover both jobs and eight idle durations. An [independent heap enumeration](../examples/dag_check.py) keeps every rotation as a separate row. It scores 192,564 candidates and checks 6,270 optima across 114 searches and 55 graph caps. The budget chart displays these optima. At the 56-bit cap 4,392 C++ graph replays check the selected jobs, matrix outputs, sampled bits, all grant and response times, tile boundaries and completion against matched controls. The Python timing model also checks the advance stream.

The shared rule improves on reuse in 16 of 24 groups. Knowing the phase helps in 15 groups. Eight groups benefit from more than two shared graph bits. For example, K = 1 and READY 10001 take 316, 314 and 310 worst-case clocks at 2, 4 and 12 bits. Graph payload omits decision logic and counters. These simulated bounds assume periodic latency with one origin per run. They do not cover a mid-run change, physical clock rate or synthesized area.

## One latency step

[Move the step by one clock](../latency-step.html) in the extracted project. The synthetic test uses a 4 × 4 mesh, K = 5, a reset at clock zero and the two-bit program `01`. It picks the extra-column job with no READY reads and one decision clock. The result is a 5 × 6 matrix. The original [hidden phase](#hidden-latency-phase) experiment keeps a constant rotation. Here it may change once.

### Replay the boundary

```sh
make build/flight
python3 examples/latency_step.py --replay 3 0 2 59
python3 examples/latency_step.py --replay 3 0 2 60
make latency-step-check
```

Arguments are the initial left rotation of (7, 1, 2, 9), the left rotation of READY 10001, the additional shift and the clock when it takes effect. The driver returns total simulated clocks and all 58 grant and acceptance pairs.

The flight option `--latency-step T,S` needs a single-credit registered link and a latency table. T is an absolute clock from 0 to 1,000,000,000. S ranges from zero through the table length minus one. For a grant at g, take the table entry at g modulo its length before T, and at (g + S) modulo its length from T onward. Add the entry to g to get the due clock. The table index continues from absolute time. A step does not restart the table or change READY. The trace includes `latency_step` with fields `clock` and `shift` when specified.

| Additional shift of two | Packet 2 grant → acceptance | Packet 3 grant → due → acceptance | Completion |
| --- | --- | --- | ---: |
| None | 49 → 59 | 59 → 61 → 64 | 628 |
| At 59 | 49 → 59 | 59 → 66 → 69 | 658 |
| At 60 | 49 → 59 | 59 → 61 → 64 | 598 |

At 59 the held response for packet 2 retires and the elastic link issues packet 3 on the same edge. Only the new grant sees the new phase. Moving the step to 60 preserves packet 3's original due time. Later grants still see the shift. The first acceptance difference is five clocks, but subsequent requests encounter different latency and READY slots. The final difference between these two replays is 60 clocks.

### Why checking grant boundaries suffices

Until the first grant at or after T, the original and changed executions have identical state apart from the phase setting. An outstanding packet keeps its original due time, even across a reset. Between two successive original grants, all step clocks strictly after the earlier grant and up to and including the later grant affect the same packets. Future grants may move. All of them use the new table. Steps after the last original grant have no effect.

The [sweep](../examples/latency_step.py) runs 20 original C++ cases and 3,540 changed cases covering four initial latency rotations, five READY rotations, three nonzero shifts and 59 intervals per combination. An independent Python schedule evaluates every integer step clock from zero through the original completion count inclusive. Each comparison checks completion, tile boundaries and the entire packet sequence. Of 35,928 points, 3,146 exceed 628 clocks. These counts describe the grid, not a probability distribution.

The [port auditor](../verify/return_path.py) latches a due time at each grant and checks reply ownership, lanes, holds and acceptance on every clock. The job checks also compare the signed product and array advances. Separate [directed tests](../tests/test_latency_step.py) cover reset cancellation, a held stale response, serial and elastic operation, tagged and drain policies, zero shift, malformed options and altered traces.

### A matching lower bound

Can a different launch graph beat 658 clocks in the worst case? Assume the same two allowed test jobs, zero to three READY samples, two independent lookup waits of zero or one clock and one fixed decision delay of one to three clocks. The graph sees only idle READY. It cannot see the latency rotation or step. The two jobs have different output shapes, so this choice applies only when either test is acceptable.

1. Fix both lookup waits at one clock. Zero, one, two or three reads then take 0, 1, 3 or 5 clocks before the decision delay. These waits are allowed, so a worst-case guarantee must cover them.
2. Fix READY to 10001. For each read count, decision delay and possible job, the [lower-bound test](../tests/test_latency_step.py) forces that stopping depth with equal branch targets. It supplies one latency rotation and step that takes at least 658 clocks. There is one exception to the fixed READY choice. An immediate extra-row decision with no reads and delay one takes 662 clocks on READY rotation four. Because it reads nothing, that rule must make the same choice on every READY rotation.
3. These 24 C++ replays cover every possible decision on those observations. A graph that stops on a particular path cannot distinguish its latency witness before launching. The two-bit column program attains 658 across the entire grid, giving a matching upper bound.

This bound uses synthetic periodic service and at most one phase change. It does not cover multiple changes, changing READY during a run, a different decision interface, or hardware timing.

## Two latency steps

The same 4 × 4, K = 5 diagnostic now allows a second change of phase. Both changes rotate the delay pattern. READY keeps its initial alignment throughout. The two allowed jobs have different output shapes. The comparison applies when either job is a valid test.

| Program | Grants | Fixed phase | Up to one change | Up to two changes |
| --- | ---: | ---: | ---: | ---: |
| Column 01 | 58 | 628 | 658 | 676 |
| Row 00 | 63 | 644 | 662 | 674 |

Each value is a worst completion count including reset, one decision clock and final commit. The two programs use two bits each and take no samples. These simulated times describe this synthetic workload. The program sizes exclude control logic.

### Replay the missed boundary

Run from the project root with a C++17 compiler, Python 3 and Node.js.

```sh
make latency-pair-check
python3 -B examples/latency_pair.py --replay column 3 0 2
python3 -B examples/latency_pair.py --replay row 3 2 2
python3 -B examples/latency_pair.py --boundary 606
python3 -B examples/latency_pair.py --grid
```

Open the [offline inspector](../latency-pair.html) locally. Choose the column example and use the three adjacent clocks. The first shift adds two slots at clock 59. The second adds one. The resulting finishes for 604, 605 and 606 are 658, 676 and 658. With the first change alone, the last grant moves from 597 to 627. The new grant at 605 is outside the original grant range.

For packet 54, a change at 605 selects a delay of nine instead of one. Its grant is at 605 either way. Without that change it is due at 606 and waits for READY until 609. With the change it is due and accepted at 614. The five-clock difference at acceptance becomes 18 by commit. Later requests also sample the ports at different times.

On the single-credit flight path, append `--latency-step 59,2 --latency-step2 605,1` to the corresponding run. The second clock must be strictly later than the first. Each shift is in [0, period). At a grant on clock g, add all shifts whose clocks are at most g to the latency index and reduce modulo the period. The initial table already includes its starting rotation. A reply in flight, held or cancelled retains its due time. The trace carries both step objects when configured. The Python planner accepts `latency_step=(59,2), latency_step2=(605,1)`.

### Why this search covers all times

The [packet search](../examples/latency_pair.py) counts panel addresses per bank on each diagonal. It records reads, forced stalls, drain clocks, writes and commit between requests. Empty gaps allow elastic refill on the acceptance edge. The first load starts on clock 2. The delay table is (7, 1, 2, 9), response READY is 10001, and read, write and commit masks are 10, 001 and 01.

At each grant, branch over no change or a nonzero rotation if budget remains. Wait for the first ready clock at or after the due clock, then service the gap to the next grant. Cache the largest possible final count by packet number, absolute grant clock, current rotation and remaining changes. For a fixed job and profile those four values determine every possible continuation. A later clock alone cannot dominate an earlier one because port phases can differ.

A shift can move forward to the next grant without changing an earlier reply. Two shifts before the same grant compose into one rotation, possibly zero. A change after the last grant is immaterial. This proves coverage for **at most** two shifts. It relies on a single active request, no staging and fixed job order. It does not model a port with two credits.

### Independent checks and lower bound

- The slower `--grid` path reruns the [corner planner](../corner_plan.py) using stride parity and periodic service jumps. It recomputes the grant list after each first change and enumerates every later grant. The counts are 20 alignments × 9 shift pairs × choose(grants, 2), giving 297,540 column and 351,540 row cases. It also checks the zero- and one-change maxima. Counts refer to input combinations, which can share outcomes.
- The sweep replays one maximizing witness per alignment, job and budget in C++ (120 runs), plus the three adjacent boundary cases. It checks the matrix, packet grants, acknowledgements, advances and tile boundaries. The [tests](../tests/test_latency_pair.py) separately enumerate ordered clock pairs for 2 × 2, K = 1, delays (1, 3), both jobs and both port modes, through the one-change worst completion inclusive. Later second changes cannot affect that prefix. They also exercise held stale replies and reject malformed or retimed traces.
- Use the same three-read launch class as in the [one-step bound](#one-latency-step). Fix both lookup waits at one clock and READY at rotation zero. For every stopping depth 0 through 3, decision delay 1 through 3 and job, the directed tests supply a hidden latency rotation and two changes that take at least 676 clocks, with one exception. An immediate row choice with delay one sees no READY samples, so it must also serve rotation two. At initial latency rotation three, shifts of +1 at 463 and 578 force 674 clocks there. Each of these 24 replays uses a fixed stopping depth. Any rule taking that path sees the same pre-launch observations. Thus every rule has a worst case of at least 674, and row 00 attains it.

No external RTL simulation, synthesized resource count, clock frequency or measured hardware performance is implied.

## Fixed product launch

A deadline bounds the slowest finish. It says little about what happens on the same memory trace when a controller changes. The [paired inspector](../fixed-launch.html) shows both questions for one product.

### What stays fixed

A 2 × 2 array multiplies two signed matrices with K = 3. Each of the three rows of A contains its one-based row number three times. Every row of B is (−1, −2, −3, −4). The twelve results are −3 × row × column with one-based indices. Both runs keep the same four tiles, snake order and 20 memory packets. Both use the same periodic port masks, forced stalls and delay table as the [two-step example](#two-latency-steps). A clock-zero reset selects the replacement job. Only its start time changes.

The reference spends one decision clock and begins loading on clock 2. A fixed delay can choose any first load clock from 2 through 9, spanning the entire adaptive budget. Ties use the earliest fixed start. The first load clock includes time spent waiting for read READY.

### A live stopping rule

On the monitored replacement path in `build/flight`, use `--start-mask 5 --decision-delay 2 --lookup-gaps 0,0`. Supply the same input job twice with `--replace 1 --reset-at 0`. The mask controls the idle prefix, leaving the replacement matrix untouched. It requires visible periodic READY and is mutually exclusive with a job selector or a fixed sample count.

The seven low bits in a decimal mask represent the internal nodes of a binary tree. At node n, a clear bit ends sampling. A set bit reads READY and moves to 2n + 1 + READY. Nodes 7 through 14 stop unconditionally. Unreachable set bits are invalid. [Stream](../src/stream.hpp) makes this decision on each sampled edge. Only a path that actually reads again pays a lookup wait. No clock after the terminating observation contributes another bit.

Mask 5 reads on clock 1. A zero ends sampling. A one requests one more sample regardless of its value. That second read consumes time and therefore cannot be removed just because both children stop. The first load is on clock 4, 5 or 6. Seven bits describe the rule itself. The count excludes wait and delay settings, state and logic. No synthesis result is inferred.

### Deadline search

For each starting READY rotation and pair of lookup waits (each zero or one), the [planner](../examples/fixed_launch.py) considers stopping or reading another bit. Stopping costs the largest finish over the four hidden latency rotations and all permitted changes for that start. Reading costs the larger of the two recursively optimized outcomes after splitting by the observed bit. A single decision delay of one, two or three clocks applies to the entire tree. The rule sees neither the latency phase nor the lookup wait settings.

| Allowed changes | Best fixed finish bound | Best adaptive bound | Mask | Decision clocks |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 268 | 268 | 0 | 1 |
| 1 | 278 | 278 | 0 | 1 |
| 2 | 292 | 290 | 5 | 2 |

With two changes, the eight fixed bounds are 292, 296, 296, 292, 292, 298, 298 and 302. An independent [test](../tests/test_fixed_launch.py) enumerates all 26 trees at all three decision delays. Only (mask, delay) pairs (5, 2), (69, 1) and (69, 2) reach 290. All three experience both 74-clock examples below.

### Shared clocks versus separate maxima

Across four latency rotations, five READY rotations and four lookup wait pairs, taking each policy's maximum separately gives 12 improved conditions, 48 ties and 20 worse conditions for mask 5. Those maxima can occur at different change times.

For a paired comparison, give both runs the same initial rotations and **identical absolute step clocks and shifts**. Take the union of both grant lists. Moving the first change forward to the next grant in that union leaves every earlier grant unaffected in both runs. Recompute both schedules, then take the union again for the second change. Changes that affect the same first grant in the union compose into one rotation. A change after the last grant of both runs is immaterial. Searching the grants of just one run can skip a boundary in the other.

| Latency, READY rotations | Changes (clock, added shift) | Fixed | Mask 5 | Difference |
| --- | --- | ---: | ---: | ---: |
| 2, 0 | (44, 3), (144, 1) | 292 | 218 | −74 |
| 3, 2 | (27, 2), (73, 1) | 206 | 280 | +74 |

Both examples observe zero on the first sample. In the loss case, the fixed and adaptive first grants occur at 13 and 15. Their first acceptances are 22 and 17. By packet three the acceptance order reverses to 27 and 37. The controller optimizes a deadline across possible runs. It cannot promise an improvement on every trace. Every one of the 80 starting conditions has examples of both signs. The grid supplies no probabilities.

### Reproduce

```sh
make fixed-launch-check
python3 -B examples/fixed_launch.py --replay 2 0 00 gain
python3 -B examples/fixed_launch.py --replay 3 2 00 loss
python3 -B examples/fixed_launch.py --grid
```

The regular check enumerates 125,539 joint representatives across 28 distinct timing cases after sharing equivalent waits. Four paired witnesses for each of the 80 conditions give 640 C++ runs, including repeats. They check observations, idle cycles, grants, acceptances, advances, tile boundaries and the signed product. The slower grid independently cross-checks the packet search with 283,360 single-schedule representatives across all eight load times using the corner planner. A smaller two-delay test compares the full set of paired completion counts against all integer clock pairs. The timing model assumes one credit, periodic service, visible idle READY and no staging.

## Slowdown budget

The [fixed product experiment](#fixed-product-launch) identified the best worst-case finish. Here the designer also specifies how much slower the chosen rule may be than an immediate launch on **any identical memory trace**. Try the [offline budget explorer](../launch-risk.html). Each dot groups rules with the same two bounds.

### Reproduce the decision

```sh
python3 -B launch_risk.py 2 1 row 52
python3 -B launch_risk.py 4 3 row 60
make launch-risk-check
python3 -B examples/risk_reference.py
```

The planner takes array side (2–4), K (1–5), job (row or column), and a nonnegative clock allowance. Use `--changes 0` or `--changes 1` to restrict the default two changes. Its JSON includes a frontier and two witnesses with initial phases, lookup waits, observed bits and cumulative changes. A witness gives the environment for one bound. The other bound can occur on a different trace.

For each environment e, compare the immediate finish B(e) with the candidate finish T(e). Both receive the same absolute change clocks and rotations. The reference has mask 0 and one decision clock. It starts loading at clock 2. Compute two separate maxima.

- Finish bound F = max over e of T(e).
- Slowdown L = max of zero and the largest T(e) − B(e).

Keep rules with L at most the allowance. Minimize F, breaking ties by L, mask and decision delay. Subtracting the two worst completion counts would pair unrelated traces.

### Results with two possible changes

| Array, K, fixed job | Allowance in clocks | Mask | Decision clocks | F | L |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 × 2, 1, row | 0–51 | 0 | 1 | 176 | 0 |
| 2 × 2, 1, row | 52–53 | 5 | 2 | 172 | 52 |
| 2 × 2, 1, row | 54 or more | 0 | 2 | 170 | 54 |
| 2 × 2, 3, column | 0–73 | 0 | 1 | 292 | 0 |
| 2 × 2, 3, column | 74 or more | 5 | 2 | 290 | 74 |
| 4 × 4, 3, row | 0–59 | 0 | 1 | 520 | 0 |
| 4 × 4, 3, row | 60 or more | 3 | 2 | 514 | 60 |

For the first workload, mask 5 makes a second observation only after a one. At allowance 52 the latest finish is 172 versus 142 for the immediate run on that trace. The largest loss occurs elsewhere, at 158 versus 106. At allowance 54, delaying by one extra clock without reading READY gives the earliest worst finish. On the larger array, mask 3 takes the second sample after a zero. The same observation is useful in different ways depending on the workload.

### Matched search

The [solver](../launch_risk.py) carries both packet positions and their next grant clocks, the shared latency phase and the remaining changes. It advances only the schedule with the earlier grant, or both on a tie. At that clock it tries keeping the phase and every permitted rotation. Previously issued requests keep their due times. Once a job finishes, its completion count is retained while the other job continues. With no changes left, the remaining deterministic suffixes can be cached separately.

Between consecutive grants in the union, moving a transition to the next grant changes neither schedule. Two transitions before that grant reduce to at most one. This covers changes on the grant edge as well as changes during a held reply. Caching identical joint states preserves each maximum and its own witness.

For every READY rotation, the solver computes the two bounds for all eight possible load times. A rule may only use the bits seen on its path. Evaluating 26 stopping trees and three decision delays reuses this table across all four lookup wait pairs. The resulting 78 choices are evaluated separately for each fixed matrix. The row job adds two rows and one column to the array side, the column job one row and two columns.

### Why the column job has no intermediate choice

At READY rotation 1, the following three synthetic environments cover every load attempt from clock 3 through 9. Each forces a 286-clock finish versus 212 for the immediate run for the starts listed.

| First load clock | Latency rotation | Changes (clock, added shift) |
| --- | ---: | --- |
| 3, 4 | 0 | (18, 3), (63, 1) |
| 5, 6, 9 | 2 | (33, 1), (79, 1) |
| 7, 8 | 0 | (45, 3), (79, 1) |

The rule cannot see the latency rotation. Its observed READY history for fixed lookup waits therefore determines which witness applies. Every choice other than immediate launch either samples or adds a decision clock, so each faces at least 74 clocks of loss somewhere. The [tests](../tests/test_launch_risk.py) replay all 77 such choices with four wait pairs in C++. This is a sufficient set of witnesses. Minimality of the set is untested.

### Independent checks and scope

The [reference](../examples/risk_reference.py) uses the corner planner to build single-run completion tables. It aligns them by absolute second-change clock and checks their differences. An unchanged set of first affected packet indices allows later first-clock choices to be skipped because they only shorten the legal suffix. A change after completion accounts for using fewer than two shifts. The three cases require 943,980 planner calls to check both maxima at 120 start and READY combinations. A separate short-period test iterates every integer clock pair for serial and elastic service.

The [replay generator](../examples/launch_risk_check.py) runs both schedules for both witnesses for every rule, giving 936 C++ runs including repeats. It checks sampled bits, matrix values, grants, acceptances and tile boundaries. The explorer stores the frontier witnesses. The seven-bit mask is a rule encoding. Logic area, clock frequency and power are unknown. All comparisons assume fixed read READY 10, write READY 001, commit READY 01, rotating response READY 10001, rotating delays (7, 1, 2, 9), one credit, forced stalls, no staging and synthetic operands. Bounds do not extend to a different read alignment.

## Alternating read phase

Keep the [slowdown experiment](#slowdown-budget) fixed except for the read port. Starting at reset clock zero, `10` accepts even clocks and `01` accepts odd clocks. Both offer half a beat per clock. The [comparison](../launch-risk.html#phase) updates with the workload and allowance above it.

```sh
make build/flight
python3 -B read_phase.py 4 3 row 60 --check
make read-phase-check
python3 -B examples/risk_reference.py
```

The [planner](../read_phase.py) first selects a rule on 10 and tests it unchanged on 01. It then compares two controllers, each scored on both alignments with the immediate baseline on the **same** alignment. The shared controller keeps the same mask and delay. The bypass controller uses the same rule on 10 and always launches immediately on 01.

In `build/flight`, add `--read-bypass 1` to a monitored `--start-mask` run with a positive decision delay and either alternating read mask. The idle read pin appears as `sample_read` only on clock 1. High makes this the sole decision clock, with loading starting at 2. Low lets the normal first response sample or decision occupy that edge. VALID is low in either case. The two READY signals are distinct. This assumes simultaneous visibility, no extra register and no change to read phase during a job. The option rejects other patterns. Use a shared rule if the idle read pin is unavailable.

| Side, K, job | Cap | Reuse on 01 | Best shared across both | Best bypass across both |
| --- | ---: | ---: | ---: | ---: |
| 2, 1, row | 52 | 178 / 60 | 176 / 0 | 172 / 52 |
| 2, 3, column | 74 | 296 / 76 | 292 / 0 | 290 / 74 |
| 4, 3, row | 60 | 524 / 82 | 520 / 0 | 518 / 60 |

Each cell shows worst finish / maximum extra clocks. For the last row, mask 3 with decision delay 2 on 01 sees response bit 1 with lookup gaps 00, initial latency and response rotations both 3, and cumulative shifts +2 at clock 41 and +3 at 330. Immediate takes 430 clocks and reuse takes 512. The bypass also takes 430 on this trace. The 524-clock finish occurs on a different trace. The shared controller needs an allowance of 80 to reach 518.

The [replay check](../examples/read_phase_check.py) runs 3 workloads × 78 rules × 2 controllers × 2 alignments × 2 extrema × 2 schedules, including repeats. It compares the bypass frontier to all 6,084 pairs of independently selectable phase rules per job. They coincide on these three jobs. The [independent check](../examples/risk_reference.py) uses 1,699,260 planner calls across 240 start and response combinations. On 01, loading at clock 2 or 3 gives the same first accepted beat at 3. The reference keeps the earliest representative and checks grant histories before sharing a timeline. These are simulated clock counts. The cost of the additional pin and selection logic has not been synthesized.

## Registered read observation

In the [packet viewer](../launch-risk.html#registered), compare the same signed product and the same external timing across four launches. The controller described above samples the idle read pin in parallel with another action. What changes if sampling must occupy its own clock?

### Timing contract

Add `--register-read 1` to a flight run with `--read-bypass 1`. After reset at 0, the C++ model emits one `read_sample` at 1, with `sample_read` and no response observation or transfer. A high pin selects a single decision edge at 2 and starts loading at 3. On a low pin the original rule begins at 2. With waits a and b, the three possible response samples move to 2, 3+a and 4+a+b. With three samples, two one-clock waits and three decision clocks, loading starts at 10. The reference always starts at 2. It pays no read observation cost.

### Reproduce the decision

```sh
make read-phase-check
python3 -B read_phase.py 4 3 row 59 --check
python3 -B read_phase.py 4 3 row 60 --check
python3 -B read_phase.py 4 3 row 80 --check
python3 -B examples/risk_reference.py
```

The planner reports a null registered choice and the minimum feasible allowance if all 78 registered rules fail. Without parallel sampling it compares the shared and registered controllers by worst finish, then maximum extra clocks, then prefers shared on ties. This choice is made before launch. If idle read READY is hidden, use shared directly. Response observations still require a visible response pin.

| Side, K, job | Extra clocks allowed | Shared | Parallel | Registered | Registered mask / delay |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2, 1, row | 52 | 176 | 172 | 172 | 3 / 1 |
| 2, 3, column | 74 | 292 | 290 | 290 | 5 / 1 |
| 4, 3, row | 59 | 520 | 520 | infeasible | — |
| 4, 3, row | 60 | 520 | 518 | 520 | 0 / 3 |
| 4, 3, row | 80 | 518 | 518 | 518 | 0 / 1 |

Entries are worst completion clocks, including all observation, lookup and decision time. At 60, shared wins the secondary comparison with zero extra clocks against 60 for registered.

### A branch changes on the same trace

The [replay generator](../examples/read_phase_check.py) holds read READY at 10, latency rotation at 0, response rotation at 4 and both lookup waits at 1. The latency table rotates by +1 at clocks 300 and 342. Select the 4 × 4 row job with K = 3. All four paths complete 39 packets and produce the same matrix.

| Controller | Mask / delay | Response samples | First accepted read | First grant | Finish | Extra |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Immediate | 0 / 1 | none | 2 | 25 | 424 | 0 |
| Parallel | 3 / 2 | 1 at 1 | 4 | 27 | 470 | 46 |
| Registered, unchanged rule | 3 / 2 | 0 at 2 and 4 | 8 | 31 | 506 | 82 |
| Registered, retuned | 0 / 3 | none | 6 | 29 | 470 | 46 |

Mask 3 asks for another bit after zero. The shifted sample adds a lookup and a second observation. Loading then misses the read slot at 6. Changes in grant timing alter subsequent delays, so adding a constant to the original total misses the failure.

### Verification boundary

The extended reference checks 270 start and response combinations with 1,888,080 single-schedule planner calls. The [tests](../tests/test_registered_read.py) use full three-bit histories and compare against separately selectable phase rules on the three workloads. The generator checks 5,616 C++ runs including repeats across all three controller types, plus the four fixed replays. Regenerate with `python3 -B examples/read_phase_check.py --write`. The comparison assumes stable alternating read alignment and the same synthetic latency model as above. The register is a timing assumption. There is no measured timing closure, logic area or power estimate.
