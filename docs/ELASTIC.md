# When can a response ID be reused?

[ArrayScope](../README.md) · [Offline viewer](../elastic.html) · [Raw totals and extreme cases](../examples/elastic.json) · [Earlier arbiter study](LEND.md)

The memory queue can release space before the receiver is ready. What can go wrong if the receiver releases the ID at the same time?

![Change in total clocks at four queue depths for Rolling and Lend](../examples/elastic.svg)

## Follow one cancelled read

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), open `elastic.html` and choose **Reset lock**. Both columns use Lend. The right column adds one entry ahead of the original-versus-copy arbiter. The viewer replays checked captures locally. To regenerate the right column from the project directory, run

```sh
make build/watch
echo '2 8 10 0 6 pool double 15 1 11 1 lend_buf 1 2 extra 9 mesh shift 0 fifo 3 2 shape 1 2 1 0' | build/watch --packed --slow-read 1
```

| Clock | Observation | Consequence |
| ---: | --- | --- |
| 5 | The memory side admits ID (0,0,0) with bytes −127 and 126. READY is low. | The queue entry is free. The receiver slot stays reserved. |
| 6 | Reset cancels the job. | The stage keeps the payload. |
| 7–8 | The same bytes appear as an old response, then transfer as a drop. | At 8, start the 15-clock window for this ID. |
| 21–22 | A copy first appears at 21 and transfers at 22. | Its age is 13 clocks at first offer. Starting at 5 would give age 16 and miss the copy. |
| 23–24 | Another copy occupies two tail clocks. | The product −25,184 was already published after 23 clocks. |

As a negative control, giving only the receiver's reuse timer the admission timestamp in a separate build caused `paired duplicate escaped receiver` on clock 21. Both correct runs finish at the same time. The [regression](../tests/test_elastic.py) checks both ages and corrupts captures to exercise loss, overwrite, reset, generation and reuse checks.

## Two boundaries

- `rolling_buf` and `lend_buf` enable the stage on shaped finite links. Remove `_buf` to run the corresponding direct path. The link can finish a beat during reset. Both handshakes pause on reset.
- `admit` records exactly one original leaving memory. Each line carries tag, slot, sequence and ordered lane/byte pairs. The receiver event prints first on the same clock. A copy uses the downstream port only.
- An empty stage bypasses if the receiver consumes the original. Otherwise it stores that packet, even when a copy wins. A full stage can refill on the drain edge. Only the old packet can transfer downstream on that edge. A stalled winner keeps the port.
- `take` or `drop` starts the lifetime H. A live result also needs collection before its physical slot is free. The receiver classifies the first copy offer through clock transfer + H inclusive, before any same-edge issue. A held copy keeps that classification. In **ID reuse**, a packet enters at 7 and transfers at 8. The ID is unavailable at 27 and reused at 28. Switch to clock 22 to see simultaneous drain and refill.

The extra entry needs **45 logical bits** in this configuration. Four signed bytes use 32 bits, the lane mask and parity use four each, tag and slot use one each, sequence uses two and valid uses one. This excludes the existing queue, receiver, replay storage, simulator timestamps and control logic. A bypass can add a combinational path. There is no synthesized area, frequency, energy or hardware measurement here.

## Matched comparisons

The [sweep](../examples/elastic.py) crosses two matrix shapes (M,K,N of 1,2,1 and 3,8,3), FIFO and three oldest-ready link timings, 1–4 bytes/clock, two parity transports, READY patterns 1, 1011 and 10, and reset pairs (0,1), (0,7), (6,7), (9,13). Read zero has a 17-clock source delay in each job. Layout skew is zero. H is 20, the stall budget is three, and the reset budget is two. Each depth has 768 matched inputs. Across four depths, two policies and two paths this gives 12,288 simulations and 1,084,324 observed clock edges including tails.

| Policy | Queue depth | Result clocks, direct → buffered | Faster | Same | Slower |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rolling | 1 | 74,064 → 71,606 | 342 | 426 | 0 |
| Rolling | 2 | 66,189 → 66,139 | 28 | 738 | 2 |
| Rolling | 3 | 65,372 → 65,361 | 6 | 762 | 0 |
| Rolling | 4 | 65,297 → 65,297 | 0 | 768 | 0 |
| Lend | 1 | 73,612 → 71,398 | 290 | 478 | 0 |
| Lend | 2 | 66,142 → 66,092 | 28 | 738 | 2 |
| Lend | 3 | 65,317 → 65,306 | 6 | 762 | 0 |
| Lend | 4 | 65,232 → 65,232 | 0 | 768 | 0 |

At depth one the relative reductions are 3.319% and 3.008% using sums of result clocks. Longer runs carry more weight. Both policies save 26 clocks in the best matched case. In **26 clocks saved**, clock 29 shows the buffered path issuing another read during a hold. In **2 clocks lost**, a cancelled packet still owns its ID at 25. Earlier issue changes the next ID from (0,0,1) at 26 to (1,0,0) at 25. At 76 the buffered path waits for ID reuse. The result moves from 124 to 126. The experiment changes available storage as well as flow control.

| Event counts across all depths | Rolling direct → buffered | Lend direct → buffered |
| --- | ---: | ---: |
| Issue blocked by queue | 42,535 → 38,054 | 42,191 → 38,232 |
| Stalled original samples | 17,925 → 18,545 | 18,127 → 18,761 |
| Issue blocked by ID reuse | 4,441 → 4,790 | 4,420 → 4,715 |
| Clocks after publication | 1,661 → 1,673 | 1,661 → 1,673 |

Backpressure moves. A smaller queue wait count can coexist with more downstream holds and a longer tail. No depth-four input finished earlier. The result does not establish that the same depth is sufficient on other workloads.

Separately, rerun the **89 earlier Lend delays** with their original stall budget of one and READY 1011. Use the old Greedy second-transfer clock as a fixed reference. All 89 buffered runs admit the second original by that clock. Only 11 deliver it by then. Compared with direct Lend, 18 results finish earlier, 71 tie and none finish later. This selected group is excluded from the table.

## Verification and limits

Run `make test` for the short regressions and `make elastic` for the complete comparison, checked viewer exports and Node playback test. Use Python 3.10+, a C++17 compiler and Node.js. The longer run reconstructs the 89 cases by replaying the earlier panel. The [independent calendar](../verify/watch.py) keeps every undelivered packet in its pending set and subtracts staged occupancy only for queue accounting. The [event ledger](../verify/elastic.py) independently checks conservation, held data, generation, sequence, ID ownership and first-offer windows. The [operand checker](../verify/source_bytes.py) maps raw downstream lanes to synthetic source bytes and recomputes the products.

The grid exercised 11,578 simultaneous replacements and 288 resets with the stage occupied. The receiver has two credits. These are finite tests of a software model with a single serializer and bounded duplicate injection. Arbitrary traffic and physical timing remain open.
