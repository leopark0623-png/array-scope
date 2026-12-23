# Choosing a reply before READY

The [two-reply experiment](PAIR.md) found two traces with identical histories that require opposite choices at clock 10. A sender that must assert VALID before learning READY cannot always reproduce that selector. What can it promise if the receiver limits stalls?

![Worst-case slack for gaps 1 through 19. Only B can lead at gaps 1–4, neither order works at 5, and only A can lead at 6–17.](../examples/guarantee.svg)

A one-clock change in the gap between original transfers can **remove** a guarantee. One more clock can **restore** it. A longer gap moves A closer to its deadline, but also brings A closer to being available when B transfers.

## Run the experiment

Use Make, C++17 and Python 3.10 or newer from the extracted project directory.

```sh
make build/watch build/guarantee
printf '4 20 11 1 12 2\n5 20 11 1 12 2\n6 20 11 1 12 2\n' | build/guarantee
printf '2 16 10111 7 16 pool double 20 1 11 1 bound 1 2\n2 16 10111 7 16 pool double 20 1 11 1 early 1 2\n' | build/watch
python3 -B -m unittest discover -s tests -p test_guarantee.py -v
python3 -B examples/guarantee_study.py --check
```

The first driver takes `gap lifetime delay_A delay_B stalls resets`. The three lines print 2 (B first), 0 (neither), 1 (A first). Value 3 permits both. The gap is positive, lifetime is 1–64, delays are 1–lifetime and both budgets are 0–64.

The [bus driver](../tests/watch.cpp) accepts an optional suffix after the two delays in the [pair format](PAIR.md). Both modes use the sole safe order when only one exists. When either works, `bound S R` chooses A and `early S R` chooses the earlier release, breaking ties toward A. Omit the suffix for the original current-READY experiment. The main matrix CLI and trace format stay unchanged.

## Contract and proof

Measure clocks relative to the second accepted original B. Let g be the gap from A to B, H the lifetime, x and y the delays. A packet meets its deadline when first presented on an awake edge. It owns the port until transfer, even across reset. The [sender](../src/stream.hpp) reserves the port from clock 1 through the second copy transfer, including idle clocks. It selects the packet before sampling READY.

| Copy | Earliest offer r | Last legal first offer D |
| --- | ---: | ---: |
| A | max(1, x − g) | H − g |
| B | y | H |

Each copy may see at most S awake VALID clocks with READY low. A shared budget of R reset clocks suppresses service starting at clock 1. Reset preserves the held packet and its stall count. Idle READY carries no promise. After admission, violating either limit through the last handshake terminates the driver with status 2.

For order i then j, the [C++ check](../src/wire.hpp) requires both inequalities.

- `r_i + R <= D_i`
- `max(r_j, r_i + S + 1) + R <= D_j`

**Sufficiency.** Present i at its first awake opportunity. If k resets have occurred through its transfer, that transfer is no later than r_i + S + k. The second offer can start on the next edge once released. At most R − k more resets can delay it. This pays for each reset once. The second packet can finish after its deadline.

**Necessity.** If either release plus R exceeds its deadline, spend the resets starting at that release. Otherwise, if both orders fail, let the sender idle until it chooses a packet. Stall that packet for S awake clocks, accept it and immediately spend all R resets. Whichever packet the sender chose, the next offer will be late. Waiting longer or adapting to earlier READY samples cannot rescue this case. The argument assumes arbitrary service within the two budgets and exactly two copies.

At gap 5 in the chart, A can start at 6. A first can push B to clock 21 against deadline 20. B first can push A to 16 against deadline 15. The signed margin in each cell is the smaller slack across the two inequalities.

An `unproven` prefix means the budgets allow a losing continuation. An actual calendar may still work. The original driver's `impossible` means neither order works on that specific calendar after those two originals. Neither outcome counts as a completed job.

## Independent checks and performance

The [Python game](../verify/guarantee.py) explores reset before selection, sender idling or choosing either eligible copy, then acceptance or a stall. It separately tests each forced order and unrestricted adaptive play. It agreed with C++ on [55,440 contracts](../examples/guarantee_game.csv) across H = 1–9, g = 1–H+1, all legal delays, S = 0–5 and R = 0–3. Adaptive play won no extra cases. The [bus reference](../verify/watch.py) also checks the actual packet sequence, tags, resets, result and drain.

The [study](../examples/guarantee_study.py) replays 8,370 synthetic signed INT8 jobs per policy on one PE with two tags, four pooled slots, two credits, one sequence bit and two slow windows. H = 20, x = 11, y = 1 and R = 2. Each nonempty five-bit READY pattern repeats. Two resets can erase two high edges. Counting lows up to the third high over all starting phases gives a safe per-pattern S. The uniform cap is 12. The selector receives the cap without the phase or the future calendar.

| Policy | Guaranteed jobs | Sum of clocks to publication | Current-READY baseline on the same jobs |
| --- | ---: | ---: | ---: |
| Uniform, A wins ties | 5,729 | 200,077 | 192,911 |
| Per pattern, A wins ties | 7,028 | 249,297 | 233,656 |
| Per pattern, earlier release wins | 7,028 | 240,880 | 233,656 |

The tighter promise admitted 1,299 more jobs. Of the remaining 1,342, **949** still worked on their particular calendars. Each admitted job discarded two copies and produced −30,728. Compare clock sums only on matched populations. The earlier release saved 8,417 clocks (3.38%) against the A tie rule, yet still cost 7,224 clocks over the current-READY baseline, which can fill spare edges with originals.

**Why can finishing the copies earlier hurt?** In the second command above, the earlier release wins the port at 13 and the other copy transfers at 14. This lets an original transfer and a new read issue at 15. Reset at 16 cancels that work. The changed slot reuse schedule pushes the last issue from 32 to 35, increasing publication time from 36 to 40 clocks. Across matched jobs the rule won 4,263 times, tied 2,758 and lost 7. See the [paired witnesses](../examples/guarantee_ties.csv) and [totals including drain](../examples/guarantee.csv).

These are simulated clocks. The experiment establishes a conditional first-offer guarantee for the duplicate injector. Original reads still depend on the surrounding memory model. It provides no general liveness guarantee for the full accelerator, RTL timing result or measured hardware throughput.
