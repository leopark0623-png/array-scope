# Can a ready read pass a cancelled one?

**Yes, without reclaiming the cancelled request's slot.** On the [wide-link reversal](QUEUE.md), a two-entry memory queue finished in **121 instead of 142 clocks** after changing the serializer alone. The narrower FIFO still finished one clock earlier. A second example shows why earlier service can hurt.

![Final job collections by elapsed time. FIFO finishes at 142 clocks and oldest ready at 121.](../examples/oldest.svg)

## Replay both outcomes

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open [oldest.html](../oldest.html) locally. Choose a pair, step through clocks 32–36, then click the chart to follow each tile. The vertical cursor marks time **after** the selected zero-based clock. The two panels show the events at that clock. The page embeds four recorded simulations.

Rebuild with Make, C++17 and Python 3.10+. The last command checks the page controls in Node against new captures.

```sh
make build/watch
build/watch <<'CASES'
2 37 1010110 9 23 pool double 20 1 11 1 greedy 3 2 extra 9 mesh shift 1 fifo 2 4
2 37 1010110 9 23 pool double 20 1 11 1 greedy 3 2 extra 9 mesh shift 1 oldest 2 4
2 13 0111100 9 23 pool double 20 1 11 1 greedy 3 2 extra 9 mesh shift 1 fifo 2 2
2 13 0111100 9 23 pool double 20 1 11 1 greedy 3 2 extra 9 mesh shift 1 oldest 2 2
CASES
python3 -B -m unittest discover -s tests -p test_oldest.py -v
python3 -B examples/oldest_study.py --check
node tests/oldest.cjs
```

**Four bytes per clock.** The read issued at 21 is cancelled at 23 and becomes ready at 58. A new job issues at 32. FIFO waits until the cancelled packet crosses the link. Oldest ready uses the idle link at 33, moving the first collection from 60 to 33. Both drop the old reply at 58. Queue waits fall from 25 to 5, but reuse waits rise from 13 to 22.

**Two bytes per clock, different READY mask and delay.** The live packet crosses at 33, stalls on the return port through 35 and transfers at 36. The cancelled reply finishes serialization at 35 and must wait behind it. FIFO collects the first useful packet at 37. The earlier collection changes later issue times relative to READY and ID availability. Compare tile endings at packets 9, 18, 26 and 35.

| Final-job clock accounting | FIFO | Oldest ready | Change |
| --- | ---: | ---: | ---: |
| Credit waits | 25 | 18 | −7 |
| Address waits | 0 | 0 | 0 |
| ID reuse waits | 8 | 7 | −1 |
| Full queue waits | 3 | 3 | 0 |
| Last issue to last collection, summed over tiles | 5 | 18 | +13 |
| Fixed work plus elapsed time through second reset | 86 | 86 | 0 |
| **Publication** | **127** | **132** | **+5** |

The wait categories use the [existing priority](QUEUE.md#memory-contract). They partition elapsed time. Several constraints can be active together.

## Arbitration and waiting bound

Replace `fifo D B` with `oldest D B` on the double-window mesh probe. Both use D entries and B bytes per clock, with each parameter in 1–4. On an idle link, scan in issue order and take the first unstarted request whose payload is ready. A packet owns all its beats, including the last. One consumer reset can cancel the packet but cannot interrupt transmission. A stalled original retains its return position. Only its actual handshake frees capacity. Greedy still arbitrates between copies and originals.

Each `select tag slot sequence` precedes the first beat in oldest-ready mode. It exposes the same physical identity as issue. The independent [Python reference](../verify/watch.py) decrements remaining bytes and locks the selected packet. [C++](../src/stream.hpp) computes its completion clock once. The [capture driver](../tests/watch.cpp) also compares the observed run with an unobserved instance.

For a ready request the wait to its **first beat** is at most **(D − 1) × ceil(4/B)** clocks here. At readiness there are at most D − 1 other entries. Only a packet already transmitting or an older request can precede it. Each consumes at most four bytes once and a new arrival is younger. A completed packet waiting for READY consumes no beats. This argument assumes continuous memory service across reset. It excludes source latency, time before admission and return stalls. Hardware would need readiness tests and age selection across up to D entries where FIFO examines the head. The model charges no extra clock for that choice.

## Results at fixed resources

The [study](../examples/oldest_study.py) runs the [1,188-input panel](QUEUE.md#comparison-on-common-inputs) under both orders at seven configurations. The mesh, input data, ID budget, copy policy, two resets and READY pattern stay fixed within each pair. The first two original handshakes determine the [copy guarantee](GUARANTEE.md). Rescheduling can change those handshakes. Time comparisons use **only** inputs admitted by both orders in that row. The previous bandwidth study instead intersected all six of its configurations.

| Entries | B/clock | Both | Only oldest ready | Neither | Faster / equal / slower | Peak live age, FIFO → oldest | Peak cancelled age, FIFO → oldest |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 4 | 917 | 0 | 271 | 0 / 917 / 0 | 5 → 5 | 40 → 40 |
| 2 | 1 | 893 | 103 | 192 | 43 / 842 / 8 | 33 → 11 | 46 → 46 |
| 2 | 2 | 903 | 59 | 226 | 80 / 819 / 4 | 32 → 7 | 42 → 42 |
| 2 | 4 | 903 | 59 | 226 | 94 / 809 / 0 | 31 → 5 | 40 → 40 |
| 4 | 1 | 893 | 223 | 72 | 111 / 782 / 0 | 38 → 15 | 46 → 49 |
| 4 | 2 | 903 | 218 | 67 | 120 / 777 / 6 | 32 → 9 | 42 → 42 |
| 4 | 4 | 903 | 220 | 65 | 156 / 747 / 0 | 31 → 7 | 40 → 40 |

No input was admitted only by FIFO in this panel. An unproven guarantee does not establish a missed deadline. With one entry, all traces agree after removing selection events. At two entries and four bytes per clock the aggregate changes from 104,234 to 103,470 clocks, a 0.73% reduction. The 21-clock example is unusually sensitive.

Age counts clocks from issue to the original handshake, including any drain after publication. The [audit](../examples/oldest_study.py) matches outstanding physical IDs, classifies cancellation from reset times and checks the first-beat bound. The maxima above use the common inputs. The two policies can issue different numbers of requests. See [all counts and waits](../examples/oldest.csv), [extreme pairs](../examples/oldest_cases.csv), [protocol tests](../tests/test_oldest.py) and [replay tests](../tests/oldest.cjs).

These are synthetic 2 × 2 mesh traces with fixed source delays. Device timing, synthesis cost, DRAM bank behavior and external RTL equivalence remain open.
