# Why an empty queue can still miss a deadline

[ArrayScope](../README.md) · [Workload driver](../examples/deadline.py) · [Python bound](../verify/restart_bound.py) · [Tests](../tests/test_deadline.py)

A controller has 20 clocks to publish a replacement tile. It checks that the request queues are empty and budgets 14 clocks, just as it would at power-on. That works at reset clock 5. At clock 7 the same decision misses the deadline by **56 clocks**.

![Observed clocks and two predictions for fourteen reset positions](../examples/deadline.svg)

## Reproduce the difference

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and run these commands from the project root with Make, a C++17 compiler and Python 3. All operands and service patterns are synthetic.

```sh
make deadline-check
make deadline-sweep
python3 -B examples/reshape_stress.py --seed 109
python3 -B examples/reshape_stress.py --seed 110
```

The first target checks the figure against 14 new C++ traces and runs the boundary tests. The sweep launches 7,776 processes. To inspect just one raw trace, change the reset clock after the three masks from 7 to 5 for the short case.

```sh
printf '1 2 2 1 20 1 1 1 7 1 2 3 5 6 7 8 1 2 1 1 4 -1 3 2\n' |
  build/split-k --posted address 2 1,1,64 1 --reshape overlap 1
```

Both inputs come from the [width conflict](RESHAPE.md). The replacement computes 4 × 3 − 1 × 2 = 10. Each accepted spill request takes the next latency from the repeating list **1, 1, 64**. Reset cancels the computation and preserves the request ordinal.

| Reset X | Old request at X | Next ordinal | New store and reload delays | Publication V | V − X | Phase bound |
| ---: | --- | ---: | --- | ---: | ---: | ---: |
| 5 | Never issued | 0 | 1, 1 | 18 | 13 | 14 |
| 6 | Still pending | 1 | 1, 64 | 82 | 76 | 78 |
| 7 | Retired on 6 | 1 | 1, 64 | 83 | 76 | 77 |

On the last row the new store issues on 12. The reload issues on 16 and returns on 80. Merge, output staging and publication take the next three clocks. Starting the latency list at zero underestimates eight of the fourteen runs. The original [shape-only budget](RESHAPE.md#how-long-can-recovery-take) allows 272 clocks for every row. The new calculation can admit the first job against a 20-clock budget. A bound above the budget alone cannot prove a miss.

## What the predictor sees

`phase_bound` accepts the next (M, K, N, depth), physical scratch budget, grant masks, queue configuration and an audited history **ending at X**. Pass only spill receipts through that clock. An empty prefix means power-on. The [adapter](../examples/reshape.py) checks the complete run separately, then passes a slice to the predictor. It never gives the predictor subsequent events, result values, the final kept count or the completion clock. This is an offline bound conditioned on a particular reset, assuming no later reset.

### Why serialization is conservative

Use an absolute cursor B, the first unused clock after all work charged so far. For mask p, G(t) is one plus the first granted clock at or after t. G is nondecreasing even when the mask wraps. A later cursor can hit a better phase but cannot finish earlier than an earlier cursor granted on the same mask.

1. **Carry.** Reconstruct panel and spill due times from accepted issues minus receipts. Buffered panels vanish at reset. The spill ordinal counts even retired requests. From X + 1, sort residual due times and advance B to G(max(B, due)) for each. Separate lanes take the later finish. A shared lane takes one sorted union. Each eligible grant serves one response, so the time until both banks empty is independent of which eligible request wins.
2. **Requests.** Consider a prefix with no further issues. By B its responses would all have drained. The next request can issue by G(B) − 1 on its request port because all older hazards would then be gone. Adding that request may steal a service slot from older work. By B, at most one extra response remains on its lane. Older requests are already due by then, and the new one is due by G(B) − 1 + delay. Charging the first response grant at or after this last time clears the enlarged prefix. This argument bounds the last completion, regardless of individual response order.
3. **Panels.** Charge every enabled mesh step before the concurrent refill. After those steps all old panel bytes are free. For a queue of S slots, the first S issues need no space credit. Before each later issue allow one install clock if all slots hold returned data. After the last return at most min(S, beats) installs remain. A buffered beat can install every clock once the mesh is finished. Panel ordinals start at zero for each window. With direct refill, serialize the reads after the mesh. With serial input, charge them at the beginning of their own pass.
4. **Sums.** Reserve slot and panel bytes before counting local pairs, including a possible final four-byte word. Charge one merge per pair. Only nonlocal intermediate sums use the posted port. Model each possible forwarding hit as a one-clock copy that leaves the request ordinal unchanged. Also consider a miss, which advances it. Keep the latest cursor for each ordinal modulo the latency period. Monotonicity lets that cursor cover all earlier ones with the same ordinal. This admits some impossible hits, which costs precision. A single path that always reloads can assign later requests the wrong delays.
5. **Publication.** Charge all final output writes, then take the next publication grant. Subtract X + 1 from the final cursor to count edges strictly after X through V inclusive.

### Regression evidence

The small sweep uses every combination of 01, 10 and 11 on read, write, mesh, response and publication ports. It crosses 243 patterns with four spill policies, two restart policies, two input configurations and two reset positions. The old job is 1×3 by 3×2 and the replacement is 1×3 by 3×1. The reset occurs immediately after the first store or one clock later for serial input, or after the first subsequent panel issue for queued input. All 7,776 runs had a stale spill response, 1,944 drained both kinds of traffic and 3,888 exercised forwarding or reuse. The bounds were conservative in all cases and none were exact in this sweep.

| Seed | Runs | Simulated clocks | Exact bounds | Sum of coarse bounds | Sum of phase bounds | Longest observed / phase / coarse |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 109 | 2,048 | 1,189,831 | 184 | 4,138,868 | 1,458,703 | 3,249 / 4,473 / 6,408 |
| 110 | 2,048 | 1,323,474 | 228 | 4,542,772 | 1,713,328 | 3,937 / 5,847 / 9,486 |

Each [run](../examples/reshape_stress.py) compares C++ with a separate Python calendar and direct integer products, then checks observed ≤ phase ≤ coarse. Totals sum one final recovery budget per run. The tighter upper bounds use additional controller state. **The simulated hardware and runtimes are unchanged.**

The examples above use preloaded descriptors. For [explicit setup](DESCRIPTOR.md), pass `descriptor=True` to both bounds. The baseline calculation assumes preloaded descriptors, fixed periodic service, positive bounded delays and work-conserving arbitration. It relies on a valid history and an unchanged controller contract. It does not budget host transfers, descriptor loading or another reset. These tests cover a finite domain. RTL timing, synthesis and hardware measurements remain open.
