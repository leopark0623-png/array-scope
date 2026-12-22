# One history, two best decisions

[Try the decision at clock 23](../range.html) · [936 workloads](../examples/range.csv) · [C++ observer](../src/flight_range.hpp) · [Python checker](../verify/prediction.py)

A receiver can learn something from a reply even when it cannot measure the exact service time. How much is enough to schedule the next request? Cases 444 and 445 give a controlled test. Their first two reads have identical timing and contents. The memory changes its pattern in only one of the two runs.

## Make the decision

Open `range.html` from the extracted project. Both jobs compute a 32-term signed dot product with two rotating slots, a guard of two clocks, zero sequence bits and an alternating ready mask of `10`.

1. Issue A at 17 and B at 18. B appears at 19 and transfers at 20. Its flight took exactly one clock.
2. A first appears at 21 and transfers at 22. It cannot have been due by 19 because the older issue wins ties. Its flight took **three or four clocks**. Either value could produce this history.
3. At 23 the controller can issue again. The previous odd launch took at least three clocks. The even launch took one. Waiting one clock looks worthwhile if that pattern persists.

| Synthetic job | Best finish if issuing at 23 | Best finish if waiting at 23 | Clear | Range | Unrestricted offline |
|---|---:|---:|---:|---:|---:|
| 444 · Stable | 89 | **87** | 116 | 87 | 85 |
| 445 · Reversal at 20 | **85** | 87 | 93 | 109 | 85 |

The first two columns fix the launches at 17 and 18, then force one choice at 23. The [search](../examples/range_study.py) explores every later eligible grant and wait in breadth-first order, merging identical states with the [two-credit transition model](LAUNCH.md). It stops at the first completion and replays the winning wait list in C++. All counts include the final store and publication. The unrestricted search can also change the initial launches.

The receiver sees the same wire events, accepted samples and issue audit through the decision. In 445 the service pattern flips while both reads are outstanding. With the initial launches fixed, any deterministic choice based on this history costs **at least two clocks in one of these jobs**, even with perfect future knowledge afterward. The full 109-clock result also reflects subsequent decisions. It would be incorrect to attribute all 24 clocks above the best finish to the first wait.

## Recover a range from the return port

The observer takes reservation addresses, clock numbers, holds, transfers and idle indications. The flight table stays on the memory side. Each read takes 1 to 64 clocks. The single work-conserving port chooses the earliest due reply, breaking ties by earlier issue. It locks a presented reply while blocked. Prediction excludes duplicate injection.

Let `i` be the issue clock and `f` the first presentation. Track the earliest possible due clock `L` of the previous winner and its issue `p`. Brackets below are one when the condition is true and zero otherwise.

- On an awake edge `t` with no offer, set the floor to `t + 1` and forget the preceding winner. A reset gives no such evidence.
- At the next first presentation, set `L = max(i + 1, L + [p > i])`. A later-issued predecessor must have won strictly earlier in due order. With no predecessor the increment is zero.
- Start the upper bound at `f`. For every outstanding reservation `j`, including this one, reduce it to at most `j + 64 - [j < i]`. An older rival must be able to lose even if it takes all 64 clocks.
- Latch the two endpoints minus `i` until transfer. Cancelled requests still occupy the port and constrain order. Their drops never train the policy. Reset clears learned estimates while preserving outstanding addresses and the physical port history.

These bounds describe the visible prefix under independent per-read delays. A known periodic table could constrain them further. The controller learns the most recent live interval for each launch parity at acceptance, clipping both endpoints to seven. Wait when the current lower endpoint exceeds the opposite upper endpoint by at least two and both entries are known. The next eligible grant is forced. The optional probe rule is unchanged. All comparisons here disable probing.

For constant flight, every learned interval contains the same clipped value, so the wait condition cannot hold. This also explains why the policy makes no voluntary waits on the 252 constant-flight jobs. A phase change breaks the assumption that a historical range describes the next read.

## Cost and results

One conservative encoding with 32-bit timestamps reserves two launch stamps per tag plus the prior issue and due floor. The latched range needs two six-bit age-minus-one fields and a hold flag. Two clipped endpoint pairs and a forced-grant flag add 13 bits. That totals **154 bits for one tag** or **346 bits for four**, assuming a reserved empty timestamp, existing clock and enable signals, and no probing. This counts dedicated tracking even if the receiver already has timestamps. The minimum reduction over up to eight reservations has a combinational cost. These are logical estimates excluding logs, wiring and arithmetic. There is no synthesis or physical timing result.

| Grid | Immediate | Accept | Offer | Clear | Range | Offline | Range faster / tied / slower than immediate |
|---|---:|---:|---:|---:|---:|---:|---|
| Original 504 | 23,779 | 22,669 | 22,766 | 22,839 | 22,747 | 20,637 | 232 / 212 / 60 |
| Previous holdout 288 | 11,971 | 11,792 | 11,802 | 11,754 | 11,826 | 11,290 | 85 / 151 / 52 |
| Additional 144 | 5,616 | 5,551 | 5,551 | 5,570 | 5,571 | 5,332 | 43 / 73 / 28 |

The first two grids reproduce the [sampling study](OFFER.md). The [additional grid](../examples/range_cases.py) crosses six flight patterns, four ready masks, three reset settings and two allocation policies. Each job has eight terms, guard five and one sequence bit. The CSV reports whole-job clocks, singleton count (`exact`), total raw endpoint differences (`width_sum`) and voluntary waits. All 9,216 live training intervals in the final generations contain the configured flight. **7,274 are singletons**. The dataset mixes different lengths and synthetic patterns. Range saves 92 clocks against Clear on the original grid, then costs 72 and one on the other grids. Immediate issue remains the default.

## Reproduce

Run in the extracted project with Make, C++17, Python 3 and Node.js.

```sh
make all build/flight-range
./build/flight-range
python3 -B examples/range_study.py --fork
python3 -B examples/range_study.py --capture 445 > reversal.json
python3 -B examples/range_study.py --check
python3 -B -m unittest discover -s tests -p test_range.py -v
python3 -B tests/tie_fault.py
node tests/range.cjs
```

The fork output lists cases 444 and 445 in order. Each lists issue then wait, with the best cycle count and the replayable defer list. In the viewer the two top buttons compare forced choices. The slider below follows the actual Range controller independently.

[The exhaustive test](../tests/flight_range.cpp) groups all 64 × 64 flight pairs for two adjacent issues under five periodic receivers by identical visible prefixes. It checks the entire possible age set, including interior values, for each prefix. The Python observer separately tracks per-reservation floors and enumerates candidate ages against rivals. [Regression tests](../tests/test_range.py) cover a reset during a hold, the 63/64 tie, changed future inputs, corrupted logs and invalid settings. Only the post-run study checks configured flight. These software checks do not establish RTL equivalence.

### A fault that passes the arithmetic check

[The tie experiment](../tests/tie_fault.py) compiles a temporary copy that allows a younger winner to tie the older request. In case 444 the first bad interval appears at 22. Its lower endpoint falls from three to two, which changes the wait at 23 into an issue. The final signed result is identical, but completion moves from 87 to 116 clocks. The independent observer rejects the first corrupted training row.
