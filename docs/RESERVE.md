# Can a different grant save the deadline?

[Try the reset controls](../reserve.html) · [Trace CSV](../examples/reserve.csv) · [Previous experiment](BURST.md) · [ArrayScope](../README.md)

A signed dot product shares one return port with copies of an earlier memory reply. A reset can remove the very clock a scheduler was counting on. Can the port still serve other reads without letting a copy arrive too late to identify?

## Replay the failure

Extract the project ZIP and open **reserve.html** locally. Pick **Save the deadline**. A reply transfers at edge 18. Three copies become eligible at 19. Each must appear within 13 clocks of the original transfer. The last legal first offer is therefore **31**. A transfer already on the port keeps its place through backpressure and resets.

| Decision | Edge 22 | Edges 23–30, including reset at 26 | Edge 31 |
|---|---|---|---|
| Gap-based slack | Copy 1 completes | Original holds, then completes | Copy 2 starts. Copy 3 will be late. |
| Reserve 2 resets | Copy 1 completes | Copy 2 holds, then completes | Copy 3 starts on time. |

The receiver identifies the last copy at 31. It can discard it on the handshake at 34 because the held packet stays unchanged. The replacement job commits **−77441** at edge 172. In **No solution**, a second reset at 30 leaves only edge 22 for completing two copies before 31. Even giving every turn to the copies fails.

## What the arbiter knows

For a burst, pair `--echo-policy reserve` with `--reset-budget N` (0 through 32). The [C++ arbiter](../src/stream.hpp) knows the periodic ready mask and observes resets as they happen. The first copy keeps its normal priority. After it completes, an original that is due may take a turn whenever [the reservation test](../src/wire.hpp) passes. Recheck after every transfer, including consecutive originals. Never preempt a held transfer.

At an awake edge **t**, let **R** be the number of copies still waiting, **D** the deadline and **L** the remaining reset budget. An original needs one handshake, then R − 1 copies must finish before the last copy can appear. Count ready edges from t through D − 1. Allow the original if there are at least **R + L**. Each future reset can remove at most one eligible edge. If a reset hits D instead, one spare opportunity earlier can carry the last offer.

There is one boundary case. With R = 1 and ready high now, the original will finish on this edge. Any awake edge in the next D − t clocks can present the last copy, even with ready low. Grant when **D − t > L**. Once the budget is exceeded, stop yielding and enforce the actual first-offer deadline as usual. The JSON records `echo.reset_budget` and `echo.resets_seen` between the saved transfer and the final first offer. Neither field changes the receiver's packet format.

## What the search found

The [driver](../examples/reserve_study.py) varies the ready period (2, 3 or 4), copy count (3, 4 or 5) and every choice of zero, one or two additional reset edges in 19–31. This gives 9 × (1 + 13 + 78) = **828 inputs**. Ready edges line up with 18. An initial reset at 0 starts the same 32-term signed workload in each case. One tag, two read credits, a three-bit sequence and unit response latency fix the initial state.

| Scheduler | Meets deadline | Misses a feasible deadline | Matches maximum original count among feasible inputs |
|---|---:|---:|---:|
| Batch | 621 | 0 | 199 |
| Gap-based slack | 466 | 155 | 417 |
| Reserve 1 reset | 482 | 139 | 400 |
| Reserve 2 resets | 621 | 0 | 504 |
| Offline search | 621 | 0 | 621 |

The search knows every reset. It branches over all legal grants starting with one due read and the first copy selected. It tracks holds and refills up to two credits until the first interruption. Reload takes 16 clocks, so no new read can issue inside the remaining window after a reset. The search maximizes completed originals strictly after edge 18 and before the last offer, including cancelled reads that still occupy the port. Of 828 inputs, **207 have no legal schedule** under these rules.

Reserve 2 admits the same inputs as batch and completes 530 originals before the final offer across them, versus zero for batch and 660 offline. In **Cost of caution**, with period 2, three copies and no extra reset, it completes two originals while the search can fit four. The 117 cases below the offline maximum show the cost of reserving capacity against possible interruptions. This metric counts port service. It gives no direct estimate of useful work, end-to-end speedup or fairness.

## Could another live policy close the gap?

Consider **Cost of caution** again. Compare no interruption with resets at 28 and 30. The two inputs look identical through 27. A scheduler that must meet both deadlines has to complete two copies by 27, because the resets can remove both remaining handshake opportunities before 31. Only four transfers fit by 27. That leaves room for at most two originals before the last copy must start. The offline scheduler can risk four originals when it knows the resets will never come.

The [causality test](../tests/test_causal.py) repeats this argument for every feasible input. At each edge, group inputs by period, copy count and resets observed so far. Intersect the legal trace prefixes within each group. A deterministic scheduler that meets every feasible deadline must use one of the shared prefixes. Maximizing over the surviving paths separately for each input gives an upper bound, since those separate choices might conflict.

Reserve 2 actually reaches each bound. Its recorded paths agree through every shared history, so the bounds hold simultaneously. The **530 versus 660** difference comes from knowing future interruptions in this grid. The result assumes the same first-copy rule, available grants, workload and two-reset limit. It says nothing about minimum peak wait or a scheduler allowed to sacrifice some deadlines.

## Reproduce and check

Use C++17, Make, Python 3 and Node.js from the project root.

```sh
make build/arrayscope build/reserve-test
./build/reserve-test
python3 -B examples/reserve_study.py --capture 4 3 26 reserve2 > build/reserve.json
python3 -B examples/reserve_study.py --check
python3 -B -m unittest discover -s tests -p test_reserve.py -v
python3 -B -m unittest discover -s tests -p test_causal.py -v
node tests/reserve.cjs
```

Run the following separately. Both exit with status 2. The driver distinguishes a missed deadline from an infeasible input by searching the same fixture.

```sh
python3 -B examples/reserve_study.py --capture 4 3 26 slack
python3 -B examples/reserve_study.py --capture 4 3 26,30 reserve2
```

In the CSV, zero denotes an absent reset. Each trace starts at 19. C and R denote completed copies and originals, lowercase letters indicate holds, X marks reset and F ends the row on the final first offer. A blank trace indicates failure. A blank offline trace means the search found no solution.

- The [C++ test](../tests/reserve.cpp) compares 26,400 decisions with 306,000 reset placements for nonempty ready patterns up to six bits, deadlines one to eight edges away and one to five copies remaining.
- The [Python verifier](../verify/wire.py) branches independently over future resets and ordinary edges. It reconstructs the arbitration from issued reads and checks holds through the final drain. The [regression](../tests/test_reserve.py) also checks causal prefixes, altered counters, malformed inputs and a burst after commit.
- Of 3,312 simulations, 2,190 produced complete traces. Every accepted path occurs in the search. Separate operand and store checks verify the final signed result, −77568 + 127 per additional reset. The other 1,122 runs rejected late offers. The [viewer test](../tests/reserve.cjs) checks the embedded data against the CSV and exercises every input.

All times come from synthetic software simulations. The search covers this single burst and refill pattern. The reservation cannot recover time already lost before it can choose a grant. This experiment provides no general guarantee for interacting bursts, changing ready patterns or unbounded interruptions. RTL simulation, area and physical timing remain open.
