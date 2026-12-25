# How many resets expose a slow read?

[ArrayScope](../README.md) · [Interactive traces](../duplex.html#bursts) · [State search](../verify/reset_graph.py) · [C++ replay driver](../examples/reset_graph.py)

The [two-reset experiment](ISSUE_GUARD.md) kept 131 delayed issue settings. When the number of resets varies, **41 of those settings** can miss the same three-clock budget. One needs eight resets before the first failure. The stronger policy uses eager issue for those 41 configurations and keeps the other 90 timeouts.

![Clock 21 after eight resets. Eager has tag 1 free while the delayed controller is still waiting for two stale replies.](../examples/bursts.svg)

## Reproduce

Use Make, a C++17 compiler, Python 3 and Node.js in the project directory.

```sh
make reset-graph-check
python3 -B examples/reset_graph.py --case 8 8 01001
python3 -B examples/reset_graph.py --case 8 4 10101 --peak
make reset-graph-audit
```

The case inputs are the two read delays and the five-bit mask. Only delayed settings retained by the earlier guard enter this search. The default prints a failure with the fewest resets, or a peak example if the timeout passes. Use `--peak` for the largest penalty. Selected H = 1 means switch to eager issue. Transfer triples give the absolute clock, operation and tag. A and B are requests, a and b are accepted current replies and s is a discarded reply.

Extract the full ZIP and open [duplex.html](../duplex.html#bursts) locally. Select a configuration and scrub the clock. The viewer shows tag ownership **before** the selected edge and the transfer at that edge. Filled bands include both endpoints. It replays C++ traces offline. After model changes, regenerate the data with `python3 -B examples/reset_graph.py --write` and the snapshot with `node tests/reset_graph.cjs --write`.

## The eight-reset failure

Both policies see delays 8 and 8, mask 01001 repeating from clock zero, and resets at 1, 2, 7, 9, 11, 12, 17 and 20. Both ultimately publish −16,256.

| Clock | Eager | Timeout 4 |
| ---: | --- | --- |
| 16 | Issue A on tag 0 | Issue A on tag 1 |
| 17 | Reset | Reset |
| 19 | Discard a previous B on tag 1 | Issue another A on tag 0 |
| 20 | Reset, one tag occupied | Reset, both tags occupied |
| 21 | Issue final A on tag 1 | No free tag |
| 24 | Discard A on tag 0 | Discard A on tag 1 |
| 26 | Issue final B | Issue final A |
| 41 / 46 | Publish at 41 | Publish at 46 |

Recovery takes 21 versus 26 clocks from the last reset. The first missed opportunity at 21 costs a whole five-clock mask period. For this configuration the search reaches 913 paired states. Every path with fewer than eight resets stays within budget.

## Why the search terminates

Use the [shared round-robin port](SETUP_PORT.md), two tags, drained spills and the same [synthetic job](../examples/fetch.py) as the previous experiment. The first reset X occurs at clock 1–4. Each subsequent X follows 1–5 clocks later, including consecutive resets. The burst can stop after any X. The quantity of interest is the difference in clocks from that X through publication, assuming no later reset.

Each interval contains at most four non-reset clocks. Setup needs at least four transfers before activation, and X takes priority even on the activation edge. Neither policy can execute or publish before the burst ends. No spill or partial result crosses these boundaries. After the last setup both controllers have the same seven-clock scalar tail, I, A, B, T, M, C and V.

The search key contains the **next mask phase** and the following information for each controller.

* Which direction wins a tie, including preference retained across X.
* Outstanding physical tags in reply order. Each entry carries the remaining delay, clipped to zero once ready. Sort by due time and then issue order **before** clipping. A newly issued request cannot overtake an already due reply.
* Every surviving request is stale. X discards the held offer, timer and partial descriptor. The payload and exact generation of an obsolete reply cannot affect arbitration or final arithmetic in this model.

For each state, finish both uninterrupted setups once. Cutting those traces after zero through four setup clocks and inserting X gives all five successors. The same gap applies to both policies. Breadth-first search stores the first path to each key. Equal keys have identical future transitions and recovery penalties. Every additional reset follows a checked successor, so revisiting a key adds no new outcome. The shortest path minimizes **reset count**, with ascending reset clocks breaking ties.

## Results and cost

The 131 graphs contain 71,203 paired states in total, counted separately per configuration. The deepest first visit takes 29 resets. The largest observed penalty is six clocks, from 18 to 24, with delays 8 and 4, mask 10101 and resets at 4, 5, 7, 11 and 13.

| Fewest resets to exceed +3 clocks | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | No violation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Configurations | 3 | 0 | 15 | 11 | 6 | 3 | 2 | 1 | 90 |

Exactly two resets were already covered. Three configurations fail with just one reset because a second reset would have interrupted the slow recovery. There are 38 additional failures that require at least three resets.

For a like-for-like traffic comparison, apply the new decisions to the **original 9,600 two-reset inputs**. The figures below reuse the checked eager and candidate rows. They do not assign probabilities to graph states.

| Policy | Delayed settings out of 480 | Stale replies | Recovery clocks summed | Maximum paired penalty in the burst model |
| --- | ---: | ---: | ---: | ---: |
| Eager | 0 | 13,049 | 195,625 | 0 |
| Two-reset guard | 131 | 12,420 | 196,024 | 6 |
| Burst guard | 90 | 12,636 | 196,075 | 3 |

The stronger guard gives up 216 saved replies and adds 51 aggregate clocks relative to the two-reset guard. It still discards 413 fewer replies than eager issue. These are simulated event counts. No device cost is inferred.

## Independent checks and limits

* The [regression](../tests/test_reset_graph.py) compares 624 unmerged schedules of one through four resets for delays 2 and 2 and mask 10111 against the independent Python reference. It also exercises equal due dates, overdue order, a deliberately corrupted priority bit, malformed inputs and 256 consecutive resets.
* The survey replays each selected example and each distinct peak witness in C++. The full audit reconstructs outstanding tags from accepted events in 4,708 distinct local suffixes. Identical local states can share a check when delay pair, timeout and future mask rotation match. Every first-reset path is checked explicitly. Each suffix verifies the incoming state, five possible successor cuts, final product and recovery time against the trace and reference.
* The finite graph covers arbitrarily many **finite** resets in this envelope. The C++ input format accepts at most 256. A burst that never ends has no publication guarantee. Larger gaps can allow activation, pending stores or earlier publication and need a different state model. No RTL equivalence, physical timing or synthesis claim follows from this check.
