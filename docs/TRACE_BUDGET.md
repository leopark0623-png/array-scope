# When an extra read ID delays the matrix

The matrix engine records each job installation. If the log cannot accept that word, it freezes the producer. A reader reset invalidates undelivered reads, but those requests keep their IDs until memory replies. A wider ID pool lets the reader start a retry sooner. If another reset intervenes, the extra retry can itself block progress.

[Open the offline comparison](../trace-reader.html#trace-budget) after extracting the project. Select **Two** and move the last reset to 90. Then select **Three** and try 101. The chart separates producer cycles, installation holds and the time left to drain the trace. The table lists stale returns and the issue history after the last reset.

![A third ID saves 45 hold clocks when the reader resets at 62 and 90](../examples/trace_budget.svg)

## Compare equal payload capacity

Each layout has two 32-bit words of trace storage in addition to the same two response slots. **Stage** uses one readable address and one waiting register. **Ring** uses two readable addresses. Both release addresses on delivery. A tag identifies a physical read, including a cancelled one. It cannot be reallocated on its return edge. The existing two-credit rule still caps live undelivered reads at two, even with four physical IDs. The additional IDs require bookkeeping, wider identifiers and selection logic. Equal payload storage does not imply equal area or frequency.

The [first experiment](../examples/trace_budget.py) repeats all [640 replacement inputs](DESCRIPTOR_LANE.md#separate-priority-from-bandwidth) for spill first and [Burst 2](REPLY_BURST.md), with bounded spill retirement, two reader IDs and no reader reset. Each run installs two records. The producer can hand off both without holding in either layout. The tests compare its entire event stream, spill arrivals and retirements.

| Reply policy | Matrix ties | Ring finishes both sooner | Joint ties | Aggregate joint clocks saved |
| --- | ---: | ---: | ---: | ---: |
| Spill first | 640 | 312 | 328 | 3,912 |
| Burst 2 | 640 | 320 | 320 | 6,040 |

The second readable address lets a second trace read overlap the first. Publication alone misses that difference.

## Separate cancelled reads from live credits

Four signed 2 × 4 by 4 × 4 jobs at depth two share the same addresses. Only the last job negates the left operand. Producer resets at local edges 35, 50 and 70 lead to installations at 11, 46, 61 and 86 in the sweeps below. The first four spill delays are 32, 32, 29 and 30, followed by unit delays. The response mask is `10000` with Burst 2. The consumer is always ready. Reader resets use elapsed edges, independent of producer resets. All indices start at zero. Durations count clocks including the final edge.

Each comparison changes only the ring's ID count from two to three within a row. Joint completion requires the matrix, all records delivered in order and every stale reply drained.

| Reader reset edges | First read / retry latency | Earlier | Tied | Later |
| --- | ---: | ---: | ---: | ---: |
| 40 through 104 | 24 / 64 | 8 | 57 | 0 |
| 62, then 63 through 110 | 24 / 64 | 40 | 8 | 0 |
| 43, 61, then 62 through 140 | 48 / 128 | 32 | 33 | 14 |

The third sweep uses a longer retry latency to expose the cost of repeated cancellation. It does not isolate reset count across rows. All inputs are synthetic and deliberately exercise contention.

### Two resets save 45 clocks with a third ID

At 62 and 90 the two-ID ring cancels reads that return at 70, 85, 135 and 150. At 90 both IDs are busy. The first retry after that reset issues at 136. Its reply takes 64 clocks, and the consumer accepts it at 201. Only then can the final job install. With three IDs, earlier retries change the outstanding requests and leave a free ID at 91. Delivery and installation move to 156. Both runs use 132 producer cycles. Holds fall from 115 to 70, so the matrix and trace finish in **247 versus 202 clocks**.

### A third reset reverses the result

Use reader resets 43, 61 and 101. With two IDs, an old request returns at 108, allowing record zero to retry at 109. With three IDs, the reader has already issued retries at 62 and 95. At 101 all three IDs now belong to cancelled reads due at 172, 190 and 223. Record zero cannot retry until 173.

| Ring IDs | First issue after 101 | Last installation | Matrix clocks | Joint clocks |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 109 | 302 | 348 | 352 |
| 3 | 173 | 327 | 373 | 377 |
| 4 | 102 | 302 | 348 | 352 |

With four IDs the first retry resumes at 102, but record one still waits until 173. The first retry date alone cannot predict the last installation. The default remains two IDs.

## Independent checks

The [record calendar](../verify/trace_budget.py) predicts acceptance, append and delivery from local install dates without stepping through elapsed clocks. This experiment uses one or two ring addresses with constant first-read latency and no reader reset. The [extended calendar](RING_SIZE.md) also handles deeper rings, periodic port service and narrow sinks. Append waits for the previous occupant's delivery. With staging, acceptance only waits for the preceding append. Without staging, acceptance coincides with append. The difference between offer and acceptance shifts later producer dates.

For the one- and two-address cases here, a delivered word has already returned at least one edge earlier, so two tags suffice to issue on append. Equal read latencies preserve issue order. Delivery is the first ready edge at least one clock after both the reply and the preceding delivery. This gives linear work in the number of records after precomputing the periodic mask. The calendar takes local install dates as input and does not predict matrix execution.

With resets, the [edge ledger](../verify/trace_reader.py) reconstructs allocation, reply timing, epochs and address ownership. A second audit counts accepted minus appended records, appended minus delivered records, physical tag lifetimes and live credits. [Tests](../tests/test_trace_budget.py) inject ID reuse, incorrect stale flags, false staging and excess reservations. They also cover consecutive resets, irregular readiness, invalid ID limits and 240 seeded trials.

## Reproduce

Use Make, C++17, Python 3.10+ and Node.js from the project directory.

```sh
make trace-budget-check
python3 -B - <<'PY'
from examples.trace_budget import replay
for jobs in (replay((62,90)), replay((43,61,101),48,128)):
    for j in jobs:
        print(j['publish'], j['joint'], j['issues'], j['stale'])
PY
```

For `build/coupled`, put `--reader-tags 3` or `--reader-tags 4` immediately before `--observe-data`. The default is 2. Descriptor tags and spill credits are separate. The command recomputes 2,560 storage runs and 768 reset runs and compares the bundled data. The [viewer test](../tests/trace_budget.cjs) uses a DOM stub. These are simulated clock counts. RTL comparison, synthesis and hardware measurements remain open.
