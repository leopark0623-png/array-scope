# Does the second slot belong in the read queue?

[ArrayScope](../README.md) · [Trace viewer](../elastic.html) · [Matched results](../examples/capacity.json) · [Original buffer study](ELASTIC.md)

**For this workload, spend the second slot on reads.** An extra queue entry can start a slow read before any packet finishes. A stage can accept only a completed response. Across 768 matched inputs, two read entries took 66,142 clocks to publish results. One entry plus a stage took 71,398. That is 7.36% fewer clocks for the deeper queue, using the staged sum as the denominator. The stage still won 17 comparisons.

![Matched simulations with one and two outstanding packets](../examples/capacity.svg)

## What changes when a reply moves?

The previous experiment added a stage and allowed another outstanding packet at the same time. The new C++ control keeps the stage and charges every staged packet against the issue limit. Let D be the number of read entries, Q the number occupied and S the number in the stage (zero or one). Test these conditions after service, before reserving a new ID. Receiver credits and ID availability still apply.

| Path | Issue condition | Maximum undelivered originals |
| --- | --- | ---: |
| Direct queue | Q < D | D |
| Capped stage | Q + S < D | D |
| Extra stage | Q < D | D + 1 |
| Deeper queue | Q < D + 1 | D + 1 |

A handoff increases S by one and decreases Q by one. Its sum stays fixed until the receiver takes or drops an original. The stage preserves oldest-completed order, including reoffers after reset. Thus the capped design can move bytes earlier while withholding the same issue credit. Receiver acceptance still starts the ID timer. This argument depends on the single serializer and fall-through path.

**Control result.** Across 4,608 direct/capped pairs, 28,147 staged originals crossed the memory boundary before delivery. Every pair matched clock by clock at the receiver, including READY, VALID, ID and data. The event comparison also matched issue, collect, wait, beat size, resets, publication, product and tail. It removes the stage-only `admit` and the queue-local occupancy field on `beat`. Each full log is separately checked against the Python calendar before those fields are hidden.

## Replay both outcomes

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `elastic.html`. Select a button, jump to the indicated clock and expand **Replay this pair** for exact commands. Clocks in the log start at zero. Counts below measure elapsed clocks to publication.

- **Queue wins** — 192 versus 234. At 22 the deeper queue issues a read with a 17-clock source delay. The single read entry still holds a cancelled request. It cannot move into the stage until 28. By 34 the deeper queue has already received another packet. The 42-clock difference accumulates across the job.
- **Stage wins** — 43 versus 41. Only the deeper queue issues at 3. Resets at 6 and 7 cancel that extra read. At 19 the stage stores the first stalled response, and the new job starts its slow read. The deeper queue waits until 20. Its extra cancelled read still needs a drop at 22.
- **Rotation helps** — 126 versus 124. Two read entries and a stage use 11 reuse waits under fixed tag priority. Preferring the other tag after each grant changes the ID at 22, avoids the wait at 76 and brings the count to five. Both tails are empty. This recovers the earlier two-clock regression.
- **Rotation hurts** — 116 versus 118. At depth three with overlapping grants and a four-byte link, rotation encounters a reuse wait at 84 while fixed priority issues. Both return the same nine integers. Fixed priority remains the default.

## Matched input grid

Each row compares D + 1 direct entries to D entries plus a stage. Both use fixed priority and Lend. Positive differences favor the deeper queue.

| D | Deeper clocks | Staged clocks | Difference | Deeper wins | Ties | Stage wins | Tail clocks, deeper / stage |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 66,142 | 71,398 | +5,256 | 582 | 169 | 17 | 223 / 852 |
| 2 | 65,317 | 66,092 | +775 | 129 | 631 | 8 | 299 / 223 |
| 3 | 65,232 | 65,306 | +74 | 24 | 744 | 0 | 299 / 299 |

Result clocks and tail clocks are separate sums. At D = 2, the deeper queue publishes sooner in aggregate but spends 76 more clocks draining. The [grid](../examples/capacity.py) uses the same synthetic operands, delays, parity formats, link modes, READY masks and reset pairs as the [earlier comparison](ELASTIC.md#matched-comparisons). Each input runs ten configurations under each of two tag priorities. This gives 15,360 runs and 1,365,079 clock edges. This finite grid weights long jobs more heavily in summed clock counts.

The optional `_rr` policy starts with tag 0. After a successful issue it prefers the opposite tag, falls back when necessary and selects the lowest legal slot within the winning tag. Waits and job cancellations preserve the preference. The existing per-slot sequence counters and reuse timers are unchanged. This differs from [rotation within a tag](ROTATION.md). Across 768 depth-two staged runs, rotation shortened seven, tied 761 and lengthened none. It saved eleven clocks in total. At depth three it shortened four and lengthened one. No rotated trace had a longer tail than its fixed-priority counterpart.

## Resource assumptions

A full response slot uses 32 payload bits, four parity bits and nine control bits (lane mask 4, tag 1, slot 1, sequence 2, valid 1). Two slots reserve 64 payload bits and 26 parity/control bits in this representation. Capping the stage changes admission only and leaves the physical stage in place. Rotating two tags adds one logical preference bit.

Read entries also track unfinished work. For example, a counter for a source delay of 0–64 needs seven bits, and a remaining-byte count of 0–5 needs three. A direct queue may share counters or store addresses instead of data. These illustrative widths exclude arbitration, age, ordering, multiplexers and the receiver. Equal outstanding capacity does not establish equal area. The C++ model uses timestamps. No synthesis or device timing was measured.

## Reproduce

From the project directory, use a C++17 compiler, Python 3.10+ and Node.js with the strict assertion module.

```sh
make build/watch
python3 -B -m unittest discover -s tests -p test_capacity.py -v
make capacity
```

The short [tests](../tests/test_capacity.py) include malformed modes, a legal but misprioritized grant, forced excess occupancy, and divergent pins and control records. The longer target regenerates and checks the comparison, the chart and the [viewer captures](../examples/capacity_view.py). The [ownership ledger](../verify/elastic.py) derives the rotating winner from live slots and recorded releases, independently of the scheduling calendar. The [source checker](../verify/source_bytes.py) also verifies downstream operands and recomputes every result.

Use `lend_buf_cap` to charge the stage, `lend_buf` to let admission release queue credit, or `lend` for a direct queue. Append `_rr` last to rotate tags. The same options work with `rolling` on shaped finite links. The table covers Lend only.
