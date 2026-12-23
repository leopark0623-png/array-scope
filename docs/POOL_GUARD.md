# Reusing a reply ID under backpressure

A four-slot receiver can have a new request and an old duplicate with exactly the same tag, slot and sequence on the same edge. The order of operations matters. [Download the ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [the five paired replays](../pool_guard.html) in a browser. Start with **Wrap under pressure** and follow the one-bit column.

| Clock | Event | Receiver decision |
| ---: | --- | --- |
| 13 | Original (−126, 125) transfers on tag 1, slot 0, sequence 0 | Remember that identity through clock 15. Issue sequence 1. |
| 14 | Sequence 1 transfers | Sequence 0 is still protected. Use slot 1. |
| 15 | The copy first appears with READY low | Mark it for discard, then issue a fresh read on tag 1, slot 0, sequence 0. |
| 18 | READY goes high | Discard the held copy. Preserve the new reservation. |
| 23 | Fresh (−15, 68) transfers | Collect the final multiply. Publish after 26 clocks and drain after 29. |

## Contract and failure boundary

The [receiver](../src/wire.hpp) stores a deadline for each (tag, slot, sequence). After an original transfer at t, including a cancelled one, an intact duplicate must **first appear by t + B**. The input classifier runs before collection and issue. On the deadline itself, it can reject the copy and permit a new reservation using that identity. A stalled copy must keep its identity and data stable. Classification stays locked even through reset and after the deadline. Reset also preserves the history and sequence counters.

[Pool](ALLOCATION.md) permits a new read alongside a cancelled sibling in the same tag. Both slots have separate histories. Cyclic blocks the whole tag until that sibling drains. Each physical slot increments its sequence on reservation, modulo the number of sequence values. With zero bits there is one value and reuse depends entirely on the timer.

**Failure outside the contract.** The [receiver test](../tests/guard.cpp) holds a cancelled sibling, wraps the other slot and forks the receiver. In one branch a copy first appears on the deadline. In the other it first appears one clock later after reassignment. The latter accepts −128 in place of 127. That alias is indistinguishable on the wire. The testbench separately reports a missed first-offer deadline as invalid stimulus. This diagnostic uses injector knowledge that the receiver lacks.

## Reproduce

Use C++17, Make and Python 3.10 or later. Node runs the offline viewer checks.

```sh
make build/watch build/guard-test
build/guard-test
printf '2 16 00011 0 9 pool double 2 1 2\n' | build/watch
printf '2 16 11000 7 16 pool double 16 1 1\n2 16 11000 7 16 pool double 16 2 1\n' | build/watch
python3 -B -m unittest discover -s tests -p test_pool_guard.py -v
python3 -B examples/pool_guard_study.py --check
node tests/pool_guard.cjs
```

The [driver](../tests/watch.cpp) accepts the [five baseline fields](WATCH.md), followed here by policy, latency pattern, lifetime B (1–64), sequence bits (0–3) and copy delay (0–B). This extension uses two tags, two slots each and two active read credits. Choose `cyclic` or `pool`. The `double` pattern adds a second slow pair at issue clocks 8 and 9 to the pair at 3 and 4. A delay of zero disables copies but keeps protection. A positive delay schedules an exact copy of the first transferred packet, even if cancelled. Older due traffic can postpone it. The copy wins a tie. An offer already on the wire stays until accepted.

The [Python calendar](../verify/watch.py) orders return events by due time and issue edge. It schedules the duplicate as an extra event without a reservation, predicts sequence values from issue counts and reconstructs legal grants from in-flight and uncollected addresses. It checks all visible events through drain, signed operands, publication time and the final dot product (−30,728). The C++ driver also reruns each input without observation to compare result and publication time.

## What does another bit buy?

The [paired sweep](../examples/pool_guard_study.py) crosses six delays (2, 3, 8, 16, 32, 64), all 31 nonempty five-bit READY masks, first reset at 3–7 and second reset 1–9 clocks later. Each of the 8,370 inputs runs with both policies, four widths and either zero or one copy. All use B = 16 and the double pattern. The copy targets the next clock. Across 133,920 captures the checker compares 5,848,235 clocks. The table sums the Pool runs with one copy per input.

| Bits | Logical deadlines | Clocks to publish | Clocks to drain | Credit waits | Address waits | Reuse waits |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 4 | 356,149 | 376,541 | 33,722 | 1,557 | 156,678 |
| 1 | 8 | 279,323 | 325,346 | 57,603 | 12,521 | 26,017 |
| 2 | 16 | 262,666 | 321,545 | 60,148 | 13,251 | 1,939 |
| 3 | 32 | 261,128 | 321,545 | 60,229 | 13,251 | 0 |

Each blocked issue opportunity counts once, after collection. Two active reads take priority (credit). Otherwise no eligible physical slot means address pressure, including a cyclic tag barrier. A free eligible slot blocked by its next sequence deadline counts as reuse. These counts span all jobs, including cancelled work. Loading, drain, publication and clocks without pending issue demand are outside the wait breakdown.

- **The extra read.** Moving from one bit to two reduced total publication time by 5.96%. It helped 2,154 inputs, tied on 6,211 and hurt five. On READY 11000, delay 16 and resets 7 and 16, the second bit admits one more read at 15. That cancelled packet takes clock 21. Another stale return moves to 25 and the final transfer slips from 31 to 35. Publication takes 38 clocks instead of 34.
- **Earlier result.** Moving from two bits to three doubled deadline entries. It saved 1,538 publication clocks across the panel with unchanged aggregate drain time. At delay 32, READY 11110 and resets 6 and 11, the final read issues at 17 instead of 28. Publication drops from 33 to 21 clocks. The last cancelled transfer still occupies clock 40.

[Totals](../examples/pool_guard.csv) include the protected controls without copies. In [paired differences](../examples/pool_guard_pairs.csv), a win means the destination publishes earlier. Savings are source minus destination clocks. Witness fields give delay, READY, first reset and second reset.

These are synthetic single-PE runs with three four-term signed INT8 jobs. The logical deadline count is four times the number of sequence values. The simulator uses fixed maximum arrays. The counts do not establish hardware area, frequency or power. Modified packets and unbounded first-offer delays are outside this experiment. A [separate study](PAIR.md) handles two independent copies. The main CLI and recorded JSON remain cyclic.
