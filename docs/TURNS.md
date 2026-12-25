# When should round robin change priority?

[ArrayScope](../README.md) · [Offline comparison](../return-lane.html#turns) · [Matrix CSV](../examples/turns.csv) · [Dot product CSV](../examples/turns-dot.csv)

An input panel and a partial-sum spill share one response lane. When only a panel is ready, should accepting it give the next tie to a spill? Both choices can satisfy the same fairness bound. Changing the answer changes when a partial sum is still available locally.

![At delay 8 the contested-only policy saves 30 clocks. At delay 9 the every-transfer policy saves 14.](../examples/turns.svg)

## Try it

Extract the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), open `return-lane.html` and scroll to **Should an uncontested transfer change the next tie?** Select **Delay 8**, then **Delay 9**. The plot uses saved simulation data. The bars show the extra clocks taken by the every-transfer rule. The equal-runtime preset shows a change in maximum waits even when both runs take 104 clocks.

With Make, C++17, Python 3 and Node.js, run from the project root.

```sh
make turns-check
make turns-sweep
```

The first command runs [directed tests](../tests/test_turns.py) and [offline control checks](../tests/turns.cjs). The second also reproduces every entry in both CSV files and the offline dataset, then runs mixed-shape and reset tests. The [driver](../examples/turns.py) uses synthetic signed operands.

## Rules and smallest observed example

The [arbiter](../src/posted.hpp) starts with panel preference. A stalled offer keeps its owner until transfer or reset. A transfer with both sources eligible counts as a contest, including a late rival that arrived during a stall.

- `--lane rr` gives the next tie to the loser after a contest. A solo transfer leaves priority unchanged.
- `--lane rr-all` gives the next tie to the opposite of the last accepted source. A solo transfer counts, including a spill completion between panel windows. Consecutive solo panel transfers all leave spill preferred.

In both cases a continuously waiting source may lose at most one service opportunity before its turn, absent reset. The losing source remains eligible, the winner releases the lane and the loser has priority on the next offer. This bounds denials at the source level. A particular reply may still wait behind other replies from its own source or through several closed receiver clocks.

The earliest differing offer in the two search grids occurs at **clock 11**. Reproduce one such dot product directly.

```sh
for mode in rr rr-all
do
  echo '1 3 1 1 26 1 1 1 -1 1 2 -3 4 7 5 -2' |
    build/split-k --refill dual --queue 2 1 11111 --posted retain 1 2 11111 --lane "$mode"
done
```

Panels transfer alone at 1, 2, 5 and 6. At 11 the first rule takes panel 0 and the second takes spill 0. Both produce −9 in 22 clocks. Maximum spill wait drops from one to zero. The [trace monitor](../verify/return_lane.py) rejects each trace under the other rule at 11.

## A one-clock reversal

Use the [shared-lane workload](RETURN_LANE.md) with shape 3 × 12 by 12 × 2, depth four, dual refill, five panel slots, ten posted slots and a single retained pair. Input panels consume 20 bytes and the response slots consume 120 bytes. Panel latency is one. Ready repeats `00011` from clock zero. The spill delay applies to both reads and writes.

| Delay | Rule | Total clocks | Peak panel wait | Peak spill wait | Reload bytes | Merge sources |
|---:|---|---:|---:|---:|---:|---|
| 8 | rr | 80 | 5 | 7 | 16 | KKKRRK |
| 8 | rr-all | 110 | 9 | 6 | 40 | RRRRRK |
| 9 | rr | 84 | 5 | 6 | 16 | KYKRRK |
| 9 | rr-all | 70 | 5 | 6 | 8 | KKKKRK |

Wait is acceptance clock minus issue clock minus configured latency. Each letter describes one pair used in a merge. K uses the last retired write, Y forwards a pending write and R reloads eight bytes. A newer completed write replaces the retained pair. A new write to the same address or a full queue can also invalidate it.

**Delay 8.** After a solo panel at 28, both sources are eligible at 29. With rr, the first store retires at 33 and its pair is still retained at 36. With rr-all, the first store retires at 29. Other stores retire at 34 and 39, so the merge at 40 must reload the first pair. Three extra reloads across the job accompany a 30-clock penalty.

**Delay 9.** The first spill becomes eligible at 30. The receiver next opens at 33. Taking the spill first delays panel completion by one clock. This shifts later writes. At 52 the every-transfer schedule can still use the pair returned at 48 because the next write completes at 53. With rr the next write completed at 49, so the merge at 51 issues a reload. The every-transfer schedule saves 14 clocks.

## Control for read latency

The slider changes both delays. The directed test `test_hold_read_delay_fixed` uses separate write and read delays for the same job. Hold reads at 8 and move writes from 8 to 9. Runtime changes from 80 versus 110 to **79 versus 69** (rr first). Hold reads at 9 and the same write change moves 84 versus 119 to 84 versus 70. Changing only the write delay is sufficient to reverse the winner in both controls.

With writes at 9 and reads at 1 both finish in 64 clocks, even though rr-all reloads eight fewer bytes. Saving a transaction need not shorten the critical path.

## Coverage and limits

For each workload, enumerate the 31 nonempty five-bit masks and delays 1 through 16. All other request and compute enables stay high. Each comparison runs both C++ policies against the [Python calendar](../verify/posted.py) and independent prefix products. [Receipt history](../verify/recovery_history.py) checks ownership. Every differing pair must fail the opposite policy check on the first changed offer.

| Workload | Pairs | Different offers | rr faster | Equal time | rr-all faster |
|---|---:|---:|---:|---:|---:|
| Matrix, 140 bytes | 496 | 101 | 44 | 442 | 10 |
| Dot, 26 bytes | 496 | 62 | 26 | 470 | 0 |

In the CSV, −1 means identical offers. The [seeded stress run](../examples/reshape_stress.py) adds 2,048 cases, including 1,536 queued runs with rr-all and 512 unqueued controls. It checks replacements, cancelled replies and recovery bounds. These counts describe a finite simulated workload. They give no hardware frequency, area or general speedup estimate.
