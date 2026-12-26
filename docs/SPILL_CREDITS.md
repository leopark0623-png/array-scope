# Reserve a reply slot before issuing a spill

A delayed response can arrive while the matrix engine is stopped. [Counting arrivals](SPILL_ARRIVALS.md) detects overflow but cannot stop a reply that is already on its way. The controller can instead reserve one credit for every accepted external partial-sum request and return it only when that request retires.

**Try it.** Extract the project, open the [offline comparison](../trace-reader.html#spill-credits) and select the original overflow with three slots. Without admission control the fourth reply overflows at clock 64. Strict admission completes in 179 clocks and same-edge recycling in 178. A four-slot reference takes 131. All three successful runs produce the same matrix. The extra clocks are the cost of limiting outstanding traffic in this example.

## When saving one clock costs 32

![One-credit comparison with delays indexed by request ID](../examples/spill_credits.svg)

Select the staged reset at 30, one credit and delays by request ID. The trace ring holds one word and has a waiting register. The first trace read takes 80 clocks. The spill controller uses the repeating grant mask `101`. Memory delays repeat as 12, 22, 40 and 52 clocks.

| Local clock | Strict | Recycle |
|---|---|---|
| 16 | Issue write 0 | Issue write 0 |
| 28 | Reply arrives, no grant | Reply arrives, no grant |
| 29 | Retire 0 and wait | Retire 0 and issue write 1 |
| 30 | Reset with no credit owed | Reset with write 1 still outstanding |
| 46 | Issue first replacement write | Wait for credit |
| 51 | Replacement in flight | Retire cancelled write 1 and issue replacement |

The extra request shifts the latency sequence. The replacement starts with a 22-clock delay under strict admission and 40 under recycling. Completion moves from 250 to 282 elapsed clocks. Change **Delay by** to **Logical operation**. Each job now starts at the first delay, and even a locally satisfied reload consumes a position in the sequence. Strict takes 253 clocks and recycling takes 252. That reversal is why the experiment reports both assignments.

## Reproduce

Run `make spill-credits-check` with a C++17 compiler, Python 3.10+, Make and Node.js. The [driver](../examples/spill_credits.py) runs 9,000 C++ simulations and checks the bundled viewer data. For a single replay after building, run

```sh
python3 -B - <<'PY'
from examples.spill_credits import Capture, PATTERNS, LogicalDelays, simulate, workload
for delays in (PATTERNS[4], LogicalDelays(PATTERNS[4])):
    args, opts = workload(30, delays, '101')
    for policy in ('strict', 'recycle'):
        job = simulate(args, opts, Capture(1, 1, 80), 1, reserve=policy)
        print(policy, job['events'][29], job['publication_clocks'], job['c'])
PY
```

Use the [coupled input format](COUPLED.md#clock-contract-and-checks) with `--reserve strict --return-buffer N --observe-data` or substitute `recycle`. Reservation requires 1–32 reply slots. Omit `--reserve` to retain the original overflow detector, which also allows zero. Event `H` with reason 4 records a wait for credit and the outstanding count. Full physical storage still takes precedence (reason 1).

- **Strict** caps outstanding replies at N before the edge. This is equivalent to limiting outstanding requests when each external issue generates exactly one reply. Local forwarding and retained hits need no credits.
- **Recycle** permits an offer at the credit limit when the controller can retire a due response on this edge. A full physical request table or an address conflict still blocks issue. Reset suppresses both retirement and issue. The single issuer holds a stalled offer stable and charges only an accepted request.
- **Resize** reduces the physical request table to N entries and leaves admission control off. This also reduces storage available for retained pairs. The synthetic budget drops from 44 to 12 + 8N bytes so operand space and spill layout stay fixed. Resizing changes two resources and is a separate design choice.

## Results

Each row sums elapsed clocks to matrix publication over the same [450 settings](SPILL_ARRIVALS.md#evidence-and-limits). The final column compares recycling against strict admission. All runs completed with the expected signed result. The unthrottled four-entry references total 56,780 clocks by request ID and 56,864 by logical operation.

| Delay assignment | Credits | Strict | Recycle | Resize | Earlier / equal / later |
|---|---:|---:|---:|---:|---:|
| Request ID | 1 | 153,889 | 152,190 | 193,839 | 380 / 60 / 10 |
| Request ID | 2 | 119,740 | 118,399 | 134,685 | 411 / 39 / 0 |
| Request ID | 3 | 89,970 | 88,935 | 113,600 | 306 / 107 / 37 |
| Logical operation | 1 | 153,255 | 151,363 | 193,875 | 390 / 60 / 0 |
| Logical operation | 2 | 117,538 | 116,171 | 132,156 | 346 / 98 / 6 |
| Logical operation | 3 | 99,371 | 98,891 | 106,407 | 295 / 147 / 8 |

## Checks and limits

The [checker](../verify/spill_arrivals.py) tracks accepted IDs until the actual retirement edge, including across resets. It rejects an unreserved offer, a spurious credit wait or a missing retirement. The separately scheduled [Python calendar](../verify/posted.py) predicts every hold, issue and retirement. The arrival checker reconstructs post-edge occupancy. Waiting replies are a subset of outstanding requests, so bounding the latter covers even a long producer hold. The converse can be expensive. In the chart the unthrottled run needs only one waiting slot, yet limiting outstanding requests to one nearly doubles its time.

[Directed tests](../tests/test_spill_credits.py) exercise stalled writes, a cancelled read, two resets before retirement, invalid options and corrupted ownership. Finite runs with recurring service do not prove liveness under arbitrary starvation. The controller models a same-edge decision without estimating its effect on clock frequency. All counts are synthetic model results. No RTL timing, physical area or hardware throughput is inferred.
