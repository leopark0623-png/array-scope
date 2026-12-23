# What do the last two replies reveal?

A scheduler that stops observing at the last read request discards some of the strongest evidence about memory timing. The [offline replay](../filter.html) compares two observation cutoffs on the same pair of jobs. Extract the ZIP and open the HTML locally.

## Read the bus

Select **Resolve 414** with every READY bit high. At clock 17, the fourth request has just issued. Patterns 414, 424 and 444 still fit the bus. A pattern gives the three repeating flight times in clocks, indexed by issue time starting at clock 7.

The new request uses slot 0. Its reply appears at clock 18 for 414. Neither 424 nor 444 can produce that offer. Press **Stop at last issue** and **Include all replies** to see the difference. The first job costs 23 clocks in either case. Under a stable pattern, delaying the next job's first read one clock cuts its runtime from 23 to 21. The pair takes **44 instead of 46** clocks.

Try **Unresolved 212**. With this READY word, 212, 222 and 242 have identical complete observations. Only 212 passes the no-loss test. Immediate issue is the conservative decision. Stalls can change these groups by moving a later request to another position in the pattern.

## Decision rule

The fixture extends the [startup experiment](PAUSE.md) to every three-digit sequence over {1, 2, 4}. Each job starts a fresh stream with resets at clocks 0 and 4, a stale transfer at 5, two read credits, a four-clock reuse guard and a four-term signed INT8 dot product. The C++ driver checks the final value of −31,826 on every run. READY can vary at clocks 8 through 31 and is high elsewhere.

1. Issue greedily throughout the first job. The [C++ driver](../tests/phase_filter.cpp) projects the recorded bus into issue slot, offered slot and transfer flag for each clock from 7 through the last transfer. Empty clocks count. This is a replay after training. It does not change the running stream.
2. The [filter](../src/phase_filter.hpp) starts with a 27-bit set and records the issue clock of each pending slot. For each surviving pattern, predict the earliest due reply, breaking ties by issue order. Discard the pattern if its prediction disagrees with the observed slot or absence of an offer. A held offer stays pending. Process transfers before adding new issues. Save a snapshot on the fourth issue and another after all replies.
3. For each pattern, the [paired search](../verify/pause.py) computes the largest change in cycles from pausing once, with both schedules on the same target READY word. Only 211, 212, 214, 412, 414, 422 and 424 never lose time across all 24-bit words. In the first three, the pause always ties. The test driver compares the compiled mask against the search.
4. Pause at clock 7 of the second job only if **every** remaining pattern passes and an external guarantee covers continuity of the sequence and its alignment across jobs. The filter receives no phase label or future READY data. Without that guarantee, issue immediately.

**Hidden change** violates the guarantee. Reusing 414 for 241 on READY word `110100011100000000000000` changes the second job from 19 to 36 clocks. **Clear history** restores 19. The warning uses simulator knowledge for the demonstration. The controller cannot detect the change before issue.

## Value of the observation

The [independent Python search](../verify/phase_filter.py) tracks groups of candidate queue states. It branches on a shared READY bit, partitions by observed issue and offer, and merges groups with matching members, queue states and last-issue snapshot at the same clock. When a group drains, its weight includes all unused suffixes. The [203 transitions](../examples/filter_classes.csv) connect 53 distinct last-issue sets to 73 distinct final sets. Each row gives a witness and a word count **per member of the final set**. The generator replays each witness for every such member in C++.

For each pattern, take the Cartesian product of independent 24-bit training and target words. The decision depends only on training. Multiply the number of eligible training words by the target word count with a strict gain, or by the sum of target cycle savings. Sum over the 27 patterns. The baseline charges both jobs, each immediate runtime occurring once per possible partner word in each position.

| Across all stable patterns | At last issue | After replies |
|---|---:|---:|
| Eligible histories out of 452,984,832 | 19,735,694 | 54,432,038 |
| Faster pairs out of 7,599,824,371,187,712 | 56,333,673,383,936 | 250,956,035,115,008 |
| Slower pairs | 0 | 0 |
| Clocks saved out of 366,365,496,922,079,232 | 156,255,188,113,312 | 696,219,331,408,480 |

These are [weighted counts](../examples/filter_cost.csv) from a finite model. The after-reply rule saves **0.190%** of total clocks, about **0.092 clocks per pair**. One extra clock charged to every pair would erase that gain. Both jobs do useful work and observation is assumed to overlap the first job. A dedicated training run would cost more. Equal input weighting describes coverage, with no traffic distribution inferred from hardware.

As a separate direct test, sweep every 12-bit training prefix in every pattern and reverse the prefix for the target, filling the remaining bits with ones. Out of 110,592 C++ pairs, 652 improve at last issue and 3,224 improve after replies. Neither rule loses time here. The best saving is seven clocks. The smaller [8-bit panel](../examples/filter_direct.csv) also runs in the browser test.

## Reproduce

From the project root with C++17, Python 3.10+ and Node.js 18+ run

```sh
make all build/phase-filter
printf '414 1 414 1 1\n414 1 241 110100011100000000000000 0\n' | build/phase-filter
python3 -B examples/filter_study.py --check
python3 -B examples/filter_study.py --audit
python3 -B -m unittest discover -s tests -p test_phase_filter.py
node tests/filter.cjs
```

Each input line gives the training phase and READY prefix, target phase and READY prefix, then a continuity flag. The driver prints the two masks, training cycles, three target runtimes (immediate, last issue, all replies) and the no-loss mask. Bit 0 is 111 and bit 26 is 444 in lexicographic order. The first line yields `76546048 1048576 23 23 23 21 14159360`.

The study covers one reset fixture, fixed arbitration and one startup action. The mask must be recomputed if the assumptions change. RTL equivalence, clock frequency, area, power and physical memory timing remain unmeasured.
