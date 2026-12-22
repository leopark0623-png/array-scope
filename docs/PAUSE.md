# A one-clock pause can cost 17 cycles

The [deployment study](DEPLOYMENT.md) found that a one-clock startup pause accounted for most of the savings on its test panel. Can that pause ever be guaranteed harmless? For the four-term reset job studied here, the answer depends on which memory timing information is available **before** issue.

Open [Startup bounds](../pause.html) locally after extracting the project ZIP. Select flight times **2 · 4 · 1** and allow 24 consecutive stalls. Both schedules have a maximum runtime of 43 clocks. Subtracting those maxima gives zero. With the *same input* on both sides, the largest difference is **36 − 19 = 17**. Just four of the 16,777,216 READY words in this phase reach it.

## Experiment

Use family 44's signed dot product, two read credits, fixed slot priority, no sequence bits and a four-clock reuse guard. Resets at 0 and 4 leave a stale transfer on slot 0 at clock 5. The next job can issue at clock 7. The immediate controller takes every available grant. The paused controller loads an enabled zero word on clock 7, then takes every grant. Both finish with −31,826.

The flight time of a read depends on its **issue clock**. Repeat either (4,1,2) or (4,1,4), including all three rotations of each, starting at clock 7. A phase label like 241 means a read issued at 7 takes two clocks, at 8 takes four, and at 9 takes one. Before clock 7 every flight takes one clock.

READY is high except at clocks 8 through 31. At those 24 clocks allow any binary word with at most K consecutive zeros. Bursts can start anywhere and repeat, separated by at least one high bit. K = 0 allows no stall. K = 24 admits every word. Count unused suffixes even when both schedules finished early. These counts describe input coverage, with no assumed traffic probabilities. The seven caps overlap.

| Phase | Worst change with isolated drops | Worst unrestricted change | Smallest number of low clocks for loss above 2 |
|---|---:|---:|---:|
| 412 | 0 | 0 | Never |
| 124 | +2 | +13 | 3 |
| 241 | +6 | +17 | 1 |
| 414 | 0 | 0 | Never |
| 144 | +3 | +12 | 3 |
| 441 | +3 | +14 | 2 |

See [the 42 cases](../examples/pause.csv) for the bounds and their replay words. The last column above uses unrestricted words.

## Follow a failure

With phase 241 and READY word `110100011100000000000000`, the paused first read misses the transfer at 9. It is due at 12, waits until 15, and keeps the already received second read from being collected until 16. The third request now issues at 16 and is due at 18, exactly when a long stall begins. Its transfer slips to 32. The immediate run has collected **all four** reads by 16.

| Read | Immediate issue / due / transfer / collect | Paused issue / due / transfer / collect |
|---|---|---|
| 1 | 7 / 9 / 9 / 9 | 8 / 12 / 15 / 15 |
| 2 | 9 / 10 / 11 / 11 | 9 / 10 / 11 / 16 |
| 3 | 13 / 15 / 15 / 15 | 16 / 18 / 32 / 32 |
| 4 | 15 / 16 / 16 / 16 | 19 / 21 / 33 / 33 |

For a smaller debugging case select **Fewest drops above +2**. Only clock 12 is low. Completion moves from 21 to 24. With the cap set to 1, the worst example instead has three isolated drops at 10, 12 and 21 and takes 25 versus 19 cycles.

## Count paired schedules

[The Python search](../verify/pause.py) advances both [queue states](../verify/launch.py) with one common READY bit. At each clock it merges prefixes with identical issued counts, ordered reply queues, tag reuse deadlines, slot preferences and current low-run length. A finished side retains its cycle count. The clock is implicit in the layer. These variables determine all future choices for this fixed pair of policies. Every suffix legal for one merged prefix is legal for the others and produces the same two finish times.

The search sums multiplicities and retains a witness with the fewest low clocks, breaking ties by preferring high bits earlier. A shared suffix preserves both rankings. After clock 31 the queues drain under high READY. The search rejects reads extending past the 64-clock input table. A separate recurrence counts words by the first high bit. The largest layer has 2,927 paired states. The joint completion histogram preserves the correlation that separate worst times lose.

[The C++ checker](../tests/pause.cpp) enumerates raw words, runs two fresh Stream instances per word and checks both signed results. It groups results by longest low run and both cycle counts. The [study script](../examples/pause_study.py) compares every joint histogram bin with Python. Its trace replays also compare the window against explicit deferrals and check wire, reuse, operand and store records. The two C++ paths share the datapath.

The full enumeration ran **100,663,296 pairs** (201,326,592 stream executions). All 42 joint histograms matched the paired search, including every bin in the unrestricted results. Each pair contributes to every cap that permits its longest burst. The count comparison checks distributions. Only the replayed examples also undergo the detailed trace audit.

## What timing information is enough?

[Screening results](../examples/pause_screen.csv) group phases by a guaranteed prefix of the flight schedule. Enable the pause for a group only if no member loses and at least one input improves. With no prefix or just the first latency, all groups must bypass. In particular 441 shares its first latency with 412 and 414 but can lose 14 cycles.

Knowing the first two entries separates **4 then 1**. Enabling only that group improves 17,732,736 of 100,663,296 phase/word pairs, ties the rest and loses none. A third entry adds no benefit. This is an offline conditional rule. A real controller would need a trustworthy timing contract at startup. It cannot obtain future latency samples from this experiment. The existing deployment table is unchanged.

## Reproduce

Use C++17, Make, Python 3.10+ and Node.js from the project root.

```sh
make build/arrayscope build/preview build/pause
python3 -B -m unittest discover -s tests -p test_pause.py
python3 -B examples/pause_study.py --check
node tests/pause.cjs
python3 -B examples/pause_study.py --replay 241 110100011100000000000000
python3 -B examples/pause_study.py --audit isolated
python3 -B examples/pause_study.py --audit full
```

The isolated audit covers 121,393 words per phase. The optional full audit launches six sequential enumerations of 16,777,216 pairs each and can take tens of minutes. To parallelize, run `build/pause 241 24 --full` and its other five phases independently. Each output row gives the maximum consecutive low count, immediate cycles, paused cycles and multiplicity. The normal test suite uses smaller complete enumerations.

These are synthetic model bounds for this workload, horizon, latency set and arbitration rule. Longer receiver stalls, other reset histories, different guard values or additional terms need new analysis. The experiment supplies no RTL equivalence, hardware timing, area or power data.
