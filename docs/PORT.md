# One read port changes the launch schedule

The [indexed table](DIRECTORY.md) reduces lookup traffic. Does that leave enough time to make a decision? The experiment runs the same signed dot product with two timed policies and two comparison schedules. Open [Policy port](../port.html) locally. Select **Show reversal** and compare the last two rows.

## A counterexample

Family 15, flight A, READY A has four terms and an always-ready sink. Flight times repeat 4, 1, 2 from clock 3. The table below counts cycles from startup through completion.

| Future READY bits | Immediate | Zero delay | On demand | Prefetch |
|---:|---:|---:|---:|---:|
| 6 | 16 | 14 | 25 | 19 |
| 63 | 16 | 14 | 26 | 28 |

With 63 future bits the last grant moves from clock 22 to 21. The corresponding flight time changes from one clock to four. The last reply is due at 25 instead of 23. Both schedules allow three more cycles for completion. Reading sooner saved a clock at launch and lost two at retirement.

With six future bits, inspect prefetch clocks 11–13. A reply occupies slot 1 at 11 and issue is blocked. At 12 no reply is offered and a grant is possible, but the last word is still in flight during the lookup. At 13 the new observation misses and immediate issue begins. Reusing the blocked decision would lose a legal grant.

## Clock contract

* Both timed modes start cold at the first decision of the last reset generation. They use the same validated format-3 image. Setup checks and the four-byte header are outside the budget.
* One dedicated 32-bit port accepts at most one payload address per clock. Word zero follows the header. A request at t supplies bits at t+1. The last word is zero-padded. The buffer holds only the current state's directory words and candidate rows. It drops them on a transition, even if the next state needs the same word.
* Fetch the cumulative offsets first, then all words covering the state's outgoing rows in increasing order. Count overlapping addresses once. This buys a fresh comparison across siblings at the cost of extra reads. It differs from the earlier profiler, which stopped at a match.
* Response service and ordered collection continue. Use the offered slot on this edge, the READY window starting now and post-collection eligibility. An incomplete lookup holds only a possible issue and keeps the same state. A match advances on blocked, issue or wait. A missing key, leaf or inconsistent eligibility switches permanently to immediate issue, still subject to credits and tag reuse.
* On demand starts the next lookup on the next edge. Prefetch uses the otherwise free request slot on a match for the first next-state word. No prediction of future return slots is required. Charge the request even if the job stops issuing. Finish the normal drain without extra controller calls.

## Results

The [CSV](../examples/port.csv) contains 120 families × 9 preview widths. Each row sums four jobs. Each mode sees the same 4,320 cases including 308 with header-only images. These synthetic cases reuse input patterns at several widths.

| Policy | Total cycles | Word requests | Eligible holds for reads | Explicit waits |
|---|---:|---:|---:|---:|
| Immediate when eligible | 115,344 | 0 | 0 | 0 |
| Original zero-delay witness | 106,403 | uncharged | 0 | see [preview](../preview.html) |
| On demand | 130,774 | 17,762 | 17,263 | 641 |
| Prefetch | 128,354 | 17,263 | 13,466 | 436 |

Prefetch wins 1,263 pairs, ties 2,609 and loses 448. It reduces total cycles by 1.85% versus demand, yet costs 11.28% more than immediate issue. The policies were selected for zero-delay decisions. Delaying a choice can change the path and the number of later requests. Adding a lookup penalty to the original cycle count cannot capture this.

In the CSV, loads count incomplete lookup edges including blocked edges. Holds count the eligible subset. Changes count decisions whose slot, READY window or eligibility differs between the first incomplete edge and comparison. There were 3,801 such decisions on demand and 3,540 with prefetch. Both modes switched to immediate issue in every job. Misses include normal ends of pruned paths. They do not by themselves establish a protocol error.

## Reproduce

From the project root with C++17, Python 3.10+ and Node.js 18+ run

```sh
make -j4 all build/preview
python3 -B examples/preview_study.py --check
python3 -B examples/port_study.py --check
python3 -B examples/port_study.py --capture 15 > build/port15.json
python3 -B -m unittest discover -s tests -p test_port.py
node tests/port.cjs
```

The [Python checker](../examples/port_study.py) rebuilds the zero-delay certificates from replayed schedules. It walks observation histories breadth first and enumerates bit positions to predict distinct word requests without decoding the packed image. A separate [queue model](../verify/launch.py) predicts live offers, credits, actions and completion before the [C++ port](../src/policy_port.hpp) runs. Every timed trace must match. The complete parsed stream must also match a manual replay with the predicted deferrals, including the signed result, operands and stores. Both replays use the same C++ datapath. The manual replay isolates controller integration.

Capture lists start at each job's begin clock and stop with the last grant. Each record contains source state, requested word (−1 for none), event, offered slot (−1 for none) and grant eligibility. L loads, B stays blocked on a matching row, I issues, W waits, M switches to fallback and G continues it. The request on a matching edge belongs to the successor.

## Limits

The single port limits bandwidth only. Address arithmetic, matching all loaded siblings and producing a successor address fit within one modeled edge by assumption. Buffer size varies with the state. There is no physical timing, synthesis, RTL or power result here. The input supplies READY lookahead explicitly. The policies cover small synthetic jobs, two credits and deterministic latency schedules. No guarantee extends to arbitrary traffic. A useful next comparison is a controller trained with these same read stalls and evaluated on unseen flight phases.
