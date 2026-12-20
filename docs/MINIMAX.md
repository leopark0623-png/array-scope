# When the fastest order misses

[ArrayScope](../README.md) · [Try the comparison](../orders.html) · [Solver](../minimax.py) · [All route bounds](../examples/orders.csv)

A scheduler must pick one tile order before it sees the stalls. Suppose the memory port can block a read for up to two clocks, all reads together can lose at most eight clocks, and writes never stall. Which order guarantees the last store by clock 38?

## A counterexample with identical inputs and traffic

The [synthetic matrices](../examples/order-3102.txt) have shapes 3 × 2 and 2 × 3. A 2 × 2 mesh visits the four output tiles, numbered in row order. Tile 3 has just one output. The cache holds all four input panels. The port transfers up to three bytes per clock and five bytes can be staged ahead. The deterministic compute holds are enabled in both runs.

| Tile sequence | No waits | Max at budget 7 | Max at budget 8 | Misses at budget 8 |
| --- | ---: | ---: | ---: | ---: |
| [3, 1, 0, 2](../examples/order-3102.txt) | 31 | 38 | **39** | 1 of 651 |
| [1, 0, 2, 3](../examples/order-1023.txt) | 32 | 38 | **38** | 0 of 651 |

Both orders read 12 bytes in six beats and write 36 bytes in fourteen beats. Give the first four reads two waits each and the last two none. Both orders produce the same matrix. Their overlap differs.

- **Start with tile 3.** Its computation lasts two clocks. The next panel needs two beats and consumes the whole window before any waits. The first four beats therefore expose all eight waits. In the C++ trace, computation occupies clocks 6 and 7, a pending read drains at 8 and the first store starts at 9.
- **Start with tile 1.** The initial load grows from two beats to three. The next panel still needs two beats but the window is four clocks long. Two waits fit inside it. The first three beats can expose at most six waits. The remaining groups have slack of two and four clocks, so no allocation of the eight waits can expose more than six. The first store starts at 13 with no drain. The job finishes earlier despite the later first store.

All four orders that take 31 clocks without waits can miss the deadline. Exactly four of the 24 guarantee it at budget eight. At budget nine none do. Counts refer to admissible scripts, with no assumption about their probabilities.

## Reproduce

From the project root, run the following commands. The two input files include identical operands and per-beat delays. The path argument changes their interpretation.

```sh
make check
python3 minimax.py 3 2 3 --size 2 --cache 4 --bandwidth 3 --stage 5 --stalls 1 --read-limit 2 --write-limit 0 --budget 8
./build/arrayscope --size 2 --cache 4 --bandwidth 3 --stage 5 --stalls 1 --resume 1 --delays 1 --trace 1 --path 3,1,0,2 < examples/order-3102.txt
./build/arrayscope --size 2 --cache 4 --bandwidth 3 --stage 5 --stalls 1 --resume 1 --delays 1 --trace 1 --path 1,0,2,3 < examples/order-1023.txt
```

Open [the local demo](../orders.html) after extracting the project. Change the budget from 7 to 8, then raise it to 9. **Auto** breaks worst-case ties by nominal time, so it switches back at 9. To keep the same routes throughout, choose 1, 0, 2, 3 manually. The lower replay attributes each marginal change by adding waits in transfer order. That attribution depends on the chosen order of addition. Each displayed time comes from the compiled sweep.

## Why the search is exact

Minimize the tuple (worst clocks, zero-wait clocks, input bytes, tile sequence). Start with the [exact zero-wait order](../phase.py) and use its [fixed-route worst case](WAITS.md) as an upper bound. For each prefix, charge all compute windows and all stores once at the start. Each transition adds only the read clocks that cannot overlap.

A read group with slack *s* and capacity *c* contributes max(0, x − s) extra clocks when assigned *x* waits, up to *c*. Record the combined capacity of all zero-slack groups, including writes, as *E*, capped at the budget *B*. Assign these waits first. Moving one wait from another group into an available zero-slack slot gains one clock and loses at most one. The remaining budget is B − E. A group whose slack reaches this remainder can never contribute. Neither can a group whose slack reaches its own capacity.

Two reductions keep the exact answer.

1. **Bound a prefix.** Its prepaid baseline plus its exposed reads plus *E* lower-bounds every completion's worst time. Compare the full lower-bound tuple with the incumbent. Remaining bytes and exposed reads are nonnegative, and extending a tile sequence cannot make it lexicographically smaller than its own prefix.
2. **Merge equivalent prefixes.** Key the state by remaining tiles, ordered LRU tags, *E* and a sorted multiset of remaining (capacity, slack) pairs. The last two tags identify the current tile and its overlap window. Equal keys admit identical continuations and identical extra latency functions. Keep the smallest baseline, breaking ties by bytes then path. A smaller remaining budget can never revive a discarded group.

At the end, solve the remaining wait allocation with the fixed-route dynamic program. Reconstruct beat-level witnesses independently from the retained paths. The reported search counters describe the robust pass only. The nominal pass and final witness reconstruction are separate.

## How small can the buffer be?

Keep the budget at eight and choose **Use minimum** in the demo. The answer is **4 B**. Drop to 3 B and the best possible worst time rises from 38 to 41 clocks. The [sizing tool](../sizing.py) returns both the first feasible design and the best failing order one byte below it, each with a delay witness. If no design meets the target, it returns the failure at the supplied cap.

```sh
python3 sizing.py 3 2 3 --size 2 --cache 4 --bandwidth 3 --stalls 1 --read-limit 2 --write-limit 0 --budget 8 --deadline 38 --max-stage 8
```

| Staging bytes | 0–1 | 2–3 | 4–8 |
| --- | ---: | ---: | ---: |
| Best worst time, clocks | 43 | 41 | 38 |

For a fixed order and delay script, capacity changes neither the cache misses nor their service times. Let *W* be the preceding compute window and *P* the sum of service times of the whole read beats that fit in the stage. The time hidden on this transition is min(W, P). Adding space can only extend that prefix. Total time therefore cannot increase, even when a late read delays the first store. Taking a maximum over the same scripts for each route and then a minimum over routes preserves this monotonicity.

Search only the possible lengths of complete beat prefixes of A, B or A followed by B. Include short panel tails at their actual size. Between these thresholds, admission is unchanged. Binary search finds the minimum, then the solver runs at one byte below it to give a literal counterexample. This proof depends on ordinal waits. An absolute-time readiness calendar would need its own argument.

The [capacity sweep](../tests/test_sizing.py) checks all 157,464 compiled runs across 0–8 bytes, including each adjacent pair for each script and route. The [browser test](../tests/orders.cjs) compares the minimum, selected order and boundary times against [208 solver queries](../examples/sizing.csv) spanning all demo budgets and deadlines. At 8 B even the largest pair of panels fits.

## Scaling check

```sh
python3 minimax.py 7 7 14 --size 4 --cache 3 --bandwidth 4 --stage 24 --read-limit 2 --write-limit 0 --budget 64
```

| Policy | Order | Read bytes | No waits | Worst clocks |
| --- | --- | ---: | ---: | ---: |
| Nominal | 7,4,3,0,1,2,5,6 | 168 | 208 | 255 |
| Minimax | 3,0,4,1,2,5,6,7 | 182 | 208 | 254 |

The second route trades 14 bytes of extra traffic for one clock in the worst case. The robust pass examines 15,727 prefix transitions, prunes 5,292 and merges 2,657. Its largest layer contains 2,280 states. It reaches 823 finalists and evaluates 106 distinct cost profiles. The [test](../tests/test_minimax.py) checks the winner against all 40,320 complete permutations using the fixed-route solver. Transition counts and simulated clocks measure different things.

## Independent checks and scope

The [compiled enumerator](../tests/waits.cpp) executes every delay script on the C++ mesh and checks each product against a direct multiplication. The [generator](../examples/order_study.py) checks 24 × 729 executions against the bounds for all 13 budgets. A second case with evictions and both read and write waits checks 28,672 executions. The eight-tile comparison exhausts orders only. It does not exhaust delay scripts.

The exact search stops at eight tiles and budgets up to 4,096 blocked clocks with 0–63 waits per beat. State count can still grow factorially. The model assumes static order, resumable reads, one shared port and fixed compute holds. A repeating ready mask, a reset during the job or a controller adapting its route to stalls needs a different analysis. These are software simulation results. Hardware timing, area and power remain unmeasured.
