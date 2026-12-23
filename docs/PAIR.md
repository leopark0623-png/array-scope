# Two duplicates on one port

Can a return port discard two old packets without confusing a missed deadline with a receiver bug? [Download the project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [the interactive map](../pair.html). Start with **A must go first**, then select **Move reset back**. One reset moves from clock 14 to 13. The number of legal first-offer pairs grows from four to twelve and the signed dot product publishes in 57 clocks instead of 62.

## Reproduce

Use Make, a C++17 compiler and Python 3.10 or newer. The map tests use Node.

```sh
make build/watch build/pair-test
build/pair-test
printf '2 2 00001 5 14 pool double 12 1 11 1\n2 2 00001 5 13 pool double 12 1 11 1\n' | build/watch
python3 -B -m unittest discover -s tests -p test_pair.py -v
python3 -B examples/pair_study.py --check
node tests/pair.cjs
```

The final field adds a second positive copy delay to the [guarded capture format](POOL_GUARD.md). Pair mode requires Pool, two tags, a lifetime of 1–64, 0–3 sequence bits and two delays in 1–lifetime. The existing one-copy input stays unchanged. No changes to the main CLI or recorded JSON.

## What is fixed?

The [stream](../src/stream.hpp) saves intact copies of the first two original transfers A and B, including cancelled reads. Their transfer times a and b are fixed before the experiment starts. Each copy is released at its original transfer plus its own delay, and both wait until at least b + 1. Each must first appear by its original transfer plus the common lifetime. Reset suppresses service for one clock. A presented packet stays locked until a non-reset READY edge, even across reset or beyond its deadline. The second packet may start on the next non-reset clock.

In the opening example A transfers at 4 and B at 9. B is available at 10. A can first appear only at 15 or 16. Reset at 14 removes a handshake, so offering B at 10 would occupy the port through 19 and block A. Instead, A appears at 15 and transfers at 19. B appears at 20, before its deadline of 21, and transfers at 24. The receiver classifies each duplicate with the same tag, slot and sequence logic as in the single-copy study.

**Feasibility is conditional on the prefix.** The offline admission test tries both orders. For a fixed order, presenting the first copy as early as possible gives the earliest possible first handshake. The other copy can start on its first available edge after that handshake. Delaying either offer cannot rescue a failed order. If neither works, the driver ends the partial transcript immediately after the second original with `impossible`. No result or completion time is counted. A different upstream issue schedule could change a and b.

## How much information does arbitration need?

The [selector](../src/wire.hpp) receives no schedule from admission. It knows the two release times, the current clock and current READY. A has the earlier deadline. Whenever A can appear, give it priority. Before A is released, B can use a READY edge immediately. Otherwise leave the port unlocked. Once A transfers, offer B as soon as eligible. Original traffic may fill unused READY edges.

Two facts explain why this works for two packets.

- If B transfers before A is eligible, A retains every possible first-offer clock.
- Otherwise, by the first eligible A edge, any B that could have appeared earlier would still be waiting. Offering A now takes the same earliest remaining handshake or an earlier one. If B could have gone first and left time for A, switching their order leaves time for B because B has the later deadline. If A must go first, the selector already uses the earliest such offer.

**A limit on a sender that cannot see current READY.** The following two masks repeat every 25 clocks. Both have resets at 5 and 13, lifetime 12 and delays 11 and 1. The [regression](../tests/test_pair.py) checks identical transcripts through clock 9.

| READY clocks in one period | Legal first offers (A, B) | Required action at 10 |
| --- | --- | --- |
| 4, 9, 10, 24 | (15, 10), (16, 10) | Offer B immediately or the first handshake slips past both deadlines. |
| 4, 9, 19, 24 | (15, 20), (15, 21), (16, 20), (16, 21) | Hold B back or it locks the port through 19. |

A sender using only past observations must make the same choice in both cases. Thus it cannot guarantee success on every individually feasible input under this contract. This experiment assumes an externally driven READY pattern independent of the sender. Connecting this strategy to a sink that waits for VALID could deadlock. The selector is a simulation tool, with no RTL timing or hardware measurements.

## Evidence

The [C++ unit test](../tests/pair.cpp) enumerates candidate offers across 131,040 combinations of lifetime, transfer gap, delays, four-bit READY word and reset positions. It also runs the selector on rejected combinations. Exactly 85,266 combinations are infeasible and 1,858 require reversing release order. Unit inputs specify transfer stamps directly. Some prefixes may be unreachable in the full stream.

The [Python reference](../verify/pair.py) enumerates every pair of awake first offers within the two windows. Two distinct edges form a valid pair exactly when the number of prior handshakes differs between them. It ranks legal pairs by earliest first handshake, then earliest A offer. When B goes first it prefers the latest B offer giving that handshake. The [calendar](../verify/watch.py) predicts the complete bus including stalled operands, grant waits, collection, reset and asynchronous drain. The [driver](../tests/watch.cpp) also compares against a run without the observer.

The [study](../examples/pair_study.py) reuses the [8,370 double-window inputs](POOL_GUARD.md) at one sequence bit. All six rows use the same synthetic four-term signed INT8 workload on one processing element. Each copy has a different source. A release-order policy always starts the earlier released copy first, with ties going to A. The last column counts feasible inputs on which that order cannot meet both deadlines.

| Lifetime | Delay A | Delay B | Completed | Impossible | Require reversal |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 1 | 1 | 4,494 | 3,876 | 0 |
| 6 | 5 | 1 | 4,494 | 3,876 | 346 |
| 6 | 6 | 1 | 4,158 | 4,212 | 252 |
| 6 | 1 | 5 | 4,494 | 3,876 | 0 |
| 6 | 6 | 6 | 3,876 | 4,494 | 0 |
| 12 | 11 | 1 | 7,712 | 658 | 90 |

Across 50,220 inputs, 29,228 completed with result −30,728 and two discarded copies. The 1,081,419 checked clocks exclude the 20,992 rejected prefixes. On 688 inputs the selector met both deadlines where release order could not. [Raw totals](../examples/pair.csv) separate A-only, B-only and flexible orders. Publication and drain sums cover different populations across rows, so use matched inputs for speed comparisons. The map adds 441 captures with a fixed prefix. Only the starred choice has a recorded simulation duration.
