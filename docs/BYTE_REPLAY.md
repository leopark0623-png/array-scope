# Find the first stale byte

[ArrayScope](../README.md) · [Offline replay](../byte-replay.html) · [Independent checker](../tests/pin_reference.py) · [Fault experiment](../tests/replace_fault.py)

A reset cancels a partially written matrix. The next job can use different inputs, so reusing an old byte can change the signed result. This experiment locates the first bad destination even when the bus and multiplier traces agree.

![The source checker flags a cancelled pair at clock 106. Values first differ at clock 112.](../examples/source_window.svg)

## Run it

Extract the project ZIP. Open `byte-replay.html` locally. Select **51 · Half-word retained**, jump to **First wrong value**, then step back one clock. The first word of the new bank has no bytes yet. Step forward and compare the two low bytes.

From the project directory with Make, C++17, Python 3.9+ and Node.js 18+ run

```sh
make byte-replay-check
python3 -B examples/replace_pins.py
python3 -B tests/replace_fault.py --json > build/byte-runs.json
```

The check compiles a disposable faulty executable, compares all five embedded traces against fresh runs and tests navigation in Node. The production binary has no fault switch. The JSON command exports the replay data separately.

To inspect an individual run, use the [stream command](STREAM_PINS.md#replay-the-experiment) with `--reset-at 51 --pin-bus parallel --replace 1 --commit-ready 00100` in place of `--reset-at 46`. Append another complete matrix problem before the heredoc terminator. For the first replay, repeat the original problem and change the first entry of A from 0 to −128. The [example](../examples/replace_pins.py) automates both arbitration policies.

## Data completion and publication

[Two-channel mode](PIN_BUS.md) with replacement adds an explicit commit offer K. The mask repeats in absolute time. A blocked K leaves the complete bank pending. Reset wins even on an eligible commit edge. The two jobs may differ in shape. The selected cache, lane count, order and arbitration policy stay fixed.

| Requested reset | Effect in the first replay stimulus | Discarded bytes | Accepted K clock |
|---:|---|---:|---:|
| 51 | Cancel after one two-byte beat | 2 | 182 |
| 127 | Cancel a complete bank at its first eligible K | 36 | 257 |
| 128 | First result is already visible | 0 | 127 |

The K clock is zero-based. The sink boundary is one greater. With reset at 51, parallel and priority service finish the data transfers at different times. Both wait for the same commit slot. In the trace, the accepted K row shows the new visible generation and zero pending bytes.

## Localize the error

The temporary build remembers bytes actually written in generation zero, keyed by physical address. During replacement it selects a remembered value at every matching destination. The store audit samples the addressed byte after assignment. A tile can skip parts of a matrix row, so the first N accepted bytes need not occupy addresses zero through N−1.

At clock 100 the bus delivers `84 ff` at addresses 0 and 1. The faulty bank writes `04 00`. Both banks subsequently store `ff ff` at addresses 2 and 3. Interpreted as a signed little-endian word, `84 ff ff ff` gives −124 and `04 00 ff ff` gives −65,532. The first difference precedes publication by 82 clocks.

The Python reference schedules each job separately, rotates readiness masks at restart, and reconstructs every PE from input coordinates. It derives destination addresses from tile geometry and bytes from unbounded integer products. It checks the observed stores, publication, transaction counters and final matrix.

## What a value check cannot see

Each row below includes both arbitration policies and every requested reset from 0 through 128. All 516 comparisons preserved the bus, pin, timing and sink summary traces.

| Change to A, zero-based | Different stored value | Reused equal bytes | No cancelled output bytes |
|---|---:|---:|---:|
| A[0,0] = −128 | 156 | 0 | 102 |
| A[0,0] = A[0,2] = 1 | 144 | 12 | 102 |

In the second stimulus, two terms cancel in column zero. A reset at 51 reuses bytes that exactly match the new result. At 56 the cancelled bank also contains part of column one, revealing a difference at clock 112, address 4. The 12 matching cases require source tracking to distinguish the two generations.

## Source tracking

Select **56 · First difference at byte 4**. Choose **First stale source** to inspect clock 106, then **Visit original write** to see where the pair came from at 49. The old and new values both read `04 00`. Choose **First wrong value** to see `fe` replace `ff` at 112. The matching-prefix case at 51 has a source mismatch and no value mismatch.

In the pin build, the sink couples each byte to a simulation tag before selecting the data to write. When the disposable selector chooses an aborted byte, its original tag travels with it. The probe keeps the existing `stores` triples and emits one `store_sources` entry per byte in the same order.

| Field | Meaning |
|---|---|
| Generation | Job 0 before reset, job 1 after restart |
| Clock | Acceptance of the source beat, including any wait for readiness |
| Tile | Position in the scheduled output order |
| Offset | Byte within the tile, starting at zero |

The Python checker derives the expected tag from the independent service calendar. It compares tags before checking values. The earliest affected destination is reported with both tags. The test also reruns the value-only comparison. The controller does not consume these tags.

| Stimulus across both policies | Paired runs | Reused bytes in at least one write | Value alarm | Source alarm | Source alarm strictly earlier than a value alarm |
|---|---:|---:|---:|---:|---:|
| Changed first word | 258 | 156 | 156 | 156 | 0 |
| Matching prefix | 258 | 156 | 144 | 156 | 144 |
| Identical retry | 258 | 156 | 0 | 156 | 0 |
| Total | 774 | 468 | 300 | 468 | 144 |

Each pair uses a clean executable and the temporary fault. The clean runs raised zero source alarms. In the other 306 fault runs no old byte was selected. The 168 cases detected only by their source include all 156 identical retries with actual reuse. Two additional tests change the output width after cancellation at 65. They verify reuse at addresses 0–7 and 12–15 while skipping 8–11.

The report arrays in the JSON export contain counts in this order — value alarm, source-only alarm, no reuse, earlier source alarm among value alarms. Each replay's `reused` rows list destination clock and address followed by the four observed source fields. Regenerate the figure with `python3 -B examples/source_window.py > examples/source_window.svg` after updating the embedded traces.

These synthetic C++ comparisons exercise one selector fault, one reset request and periodic masks. They do not establish general fault coverage. An upstream error can arrive with a valid new sink tag. The six-clock lead describes detection in one trace. Physical cost, RTL timing and hardware throughput remain unverified.

## Controller replay

Can a transfer change without moving the finish clock? [Open the comparison panel](../byte-replay.html#compare) in the extracted ZIP. Select the changed operand, jump to the first difference and step forward to clock 547. Then jump to the first accepted store. The byte on the held request changes five clocks before the receiver accepts it.

This separate experiment uses one-byte transfers with three products per stream and no reset. It starts from [retry case 785345](TAIL.md#retry-pruning). After one warm-up pair the controller observes eligibility at 532. For the baseline the descriptor arrives at 532, leaving no time to forecast. Stream A publishes at 538. Three pause clocks put the first stream B request at 542. Panel A in the table means the left operand of a stream B product.

| Synthetic run | First difference from baseline | First accepted read | First accepted C store | Pair finish |
| --- | --- | ---: | ---: | ---: |
| Baseline | None | 547 | 563, byte 0x01 | 674 |
| Remove slot 8 of every 11 read clocks | Ready drops at 547 | 548 | 567, byte 0x01 | 674 |
| Change the low bit of the first operand | Byte 0x80 becomes 0x81 at 542 | 547 | 563, byte 0x80 | 674 |

All three runs use the same write and reader calendars. Changing the read mask from `10100000111` to `10100000011` shifts the first store four clocks. Waiting for publication absorbs the change. Changing the signed operand from −128 to −127 changes the first dot product from −16,383 to −16,256. Its low byte changes even though timing is identical. Each variation is a new C++ execution with a controlled input change. Comparing only the last publication misses both.

Two additional presets vary descriptor arrival. At 147 the forecast rejects 535 and accepts 536. The decision registers at 532, A publishes at 536 and B runs from 540 through 658. At 148 the second trial runs out of time. The B trace matches the baseline exactly. The panel lists forecast candidates separately from the sampled B offers. A different start is reported as a coverage difference because there is no sample before launch to identify its cause.

### Replay and compare

Run from the project root with Make, C++17, Python 3.9+ and Node.js 18+. Choose a new export directory or unused filenames. Existing CSV files are protected.

```sh
make pair-trace-check
python3 -B tests/pair_trace.py --export build/traces
python3 -B tests/pair_trace.py --compare build/traces/late.csv
python3 -B tests/pair_trace.py --compare build/traces/grant.csv
```

The last command deliberately returns 1 and prints `[547, "ready", 1, 0]`. Exit 0 means all samples match the baseline. Exit 2 signals an unreadable or malformed comparison input. The local CSV panel also accepts the text of a capture. Use **Fill with baseline** to edit a single field and compare it offline.

```csv
clock,generation,panel,tile,offset,ready,byte,input,input_tile,input_offset,input_ready,input_byte
542,0,A,0,0,0,128,-,-1,0,0,-1
```

Use consecutive absolute clocks, one row per clock, in decimal without quotes or spaces. Generation counts products from 0 through 2. A, B and C carry a tile index, a tile-local byte offset, a 0 or 1 ready bit and an unsigned byte. K indicates publication. Idle channels use `-`. K and idle use tile −1, offset 0 and byte −1. The last five fields describe an overlapping operand request during a store. The primary and concurrent channels are always compared, including stalls. Invalid fields, repeated clocks, interior gaps and unknown logic values fail parsing. The first unequal field follows header order. Different start or end clocks count as unequal coverage.

### Independent checks and limits

The [batch driver](../tests/commit_batch.cpp) adds `--capture-pair` to the pruned search format. It prefixes the second stream summary with semicolon-terminated sample rows and a `#` separator. The [Python comparator](../tests/pair_trace.py) rebuilds each B product using an independent byte calendar, fixed publication slots and reader arbitration at the observed launch. The existing parser also checks the signed products. The [tests](../tests/test_pair_trace.py) regenerate all 1,134 retry cases and check 216,108 clock rows, including 3,713 simultaneous offers and 65,830 accepted data bytes across both channels. [Node tests](../tests/pair_trace.cjs) exercise all five presets and pasted CSV in a mock DOM.

These traces end at the third B publication. Reader completion is checked separately and may be later. The comparator cannot identify internal causes, observe A before launch, or establish RTL equivalence. The synthetic retry cases are a selected stress set. Counts do not predict hardware throughput or failure rates.

## Handoff and reader release

[Move the reader phase](../byte-replay.html#handoff) in the offline demo. A producer publishes a result when it accepts a K transfer. A consumer may still be reading an older generation. The pair finishes on the later of the last B publication and the final accepted read of the first B result. All times below are absolute, zero-based clock indices.

### Two lost opportunities

Case 861456 uses three result banks and a fair shared output port. A publishes at 390. Twelve idle clocks put the first B request at 403. A reader takes one signed word at a time from a four-word matrix. At phase p it may read only when the clock modulo 30 equals p. The phase changes the placement of opportunities while keeping their frequency fixed.

| Reader phase | Read opportunities lost to stores | Accepted reads | Last B publication | Pair finish |
| ---: | --- | --- | ---: | ---: |
| 8 | 488, 548 | 458, 518, 578, 608 | 554 | 608 |
| 9 | None | 459, 489, 519, 549 | 554 | 554 |

At 458 phase 8 takes the first word one clock earlier. At 488 a store wins the port. Fairness protects the next eligible read at 518. The reader loses again at 548. The two conflicts cost two full periods. The reader finishes 59 clocks later, but five of those clocks overlap production. The net difference in pair finish is 54 clocks.

The two runs have identical captured producer fields through 554. At 554 generation 2 becomes visible. The phase 8 reader still owns generation 0, so the model retains 16 bytes. The last read at 608 releases that bank. Phase 9 needs no retention after 549. Among all 30 phases, 9 and 11 tie for earliest finish. The controller runs again for every phase and may choose a different A publication in other runs. This synthetic example was selected for its long delay. It gives no general speedup estimate.

### Reproduce a difference

Run these commands from the project root in a clean output directory. The last command intentionally exits with status 1.

```sh
make reader-tail-check
python3 -B tests/reader_tail.py --export build/handoff
python3 -B tests/reader_tail.py --compare build/handoff/phase-8.csv
python3 -B tests/reader_tail.py --compare build/handoff/phase-9.csv --prefix build/handoff/first.json
```

The comparison always uses phase 8 as its reference. It prints `[69, 458, "accepted", 1, 0]` for phase 9. Row 69 is the first unequal row. The optional JSON contains both prefixes through that row and their column names. The first 69 rows agree. A prefix preserves the evidence needed for comparison and does not contain a restartable simulator state. Output files use exclusive creation. A match returns 0 and malformed comparison input returns 2.

The [C++ driver](../tests/commit_batch.cpp) uses `--handoff-pair` with the pruned descriptor format. The [exporter](../tests/reader_tail.py) inserts a stage after the clock in the earlier CSV schema and appends reader owner, visible generation, word index, signed word, acceptance and retained bytes after the edge. Owner −1 means no reader sample. Stages A, pause, B and drain cover the last A commit offers, explicit idle clocks, B production and any remaining reads. Use the command line for this extended format. The older CSV panel continues to accept the original 12 columns.

The [tests](../tests/test_reader_tail.py) use the selected target as a stimulus. Python derives A eligibility from the input jobs, checks when the target can fire, and schedules B from that prediction. It reconstructs reader grants from the output calendar and signed words from matrix multiplication. It checks 238,116 clocks from 1,134 retry pairs, including 13,336 pause clocks and 500 clocks after final publication. In 30 pairs the reader finishes later, in two it ties and in 1,102 it finishes earlier. The 30-phase sweep is a separate experiment.

In case 785345 with a late descriptor, adding a fourth pause clock changes stage B to pause at 542. Deleting row 542 instead leaves 543 as the next timestamp, which the comparator reports as missing coverage. The first divergence identifies an observable difference. It cannot determine why a sample was lost or independently prove the choice of forecast target. The results are from software models.
