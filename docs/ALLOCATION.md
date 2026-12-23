# Can four reply slots do the work of six?

**Yes on the original test panel. A second slow memory window exposes the limit.** The four-slot pool matched six slots on all 8,370 original inputs. It fell behind on 434 of the 8,370 new ones. In this experiment a request consumes a slot until it is collected or its cancelled response transfers.

## Try a one-clock change

Download the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [allocation.html](../allocation.html) locally. Each card shows the slot states **after** the selected edge. The bar measures elapsed clocks, including gaps. Gold covers memory traffic after result publication.

1. Select **One free slot**. Reset at clocks 5 and 9 leaves three old reads. At clock 12 Pool can allocate address 1.1 while its sibling 1.0 is still occupied. Whole cannot find an entirely free tag. Pool publishes after 32 clocks and finishes draining after 80. Whole takes 102 for both.
2. Select **All four busy**. Moving the second reset to clock 10 lets the interrupted job issue at 9. That fills the last slot. Pool and Whole now take 107 clocks to publish. Three takes 32 and drains by 85.
3. Select **Same-tag reuse**. At clock 15 the stale transfer frees 0.0 before the new read claims it. An old read at 0.1 still blocks allocating the entire tag. Step back once to see the previous owners.

## Which state can be shared?

| Viewer | Tags × slots | Decision at issue |
| --- | --- | --- |
| Wrap | 2 × 2 | Use generation modulo two. Wait if this tag still has cancelled reads. |
| Whole | 2 × 2 | On the first grant, bind the lowest available tag without cancelled reads. Keep it until reset. |
| Pool | 2 × 2 | Choose the lowest free tag.slot address for every read. Other slots of that tag may still be draining. |
| Three | 3 × 2 | Use generation modulo three. Each job in this test gets a distinct tag. |

All four schedules have two active read credits and one return port. The two new policies use the existing tag and slot fields. They consult receiver occupancy after service and collection. They cannot see future resets, latency values or READY. The [receiver](../src/wire.hpp) tracks cancellation by physical slot. A reset clears buffered data but leaves unreturned packets in their slots. A stalled packet retains its address and payload across reset. Pool can share a tag because no two outstanding reads can occupy the same **pair** of tag and slot.

This relies on exactly one response per request. A late duplicate after address reuse could be mistaken for a current read. This panel runs the [C++ policies](../src/stream.hpp) without copies or guards. A separate [guarded Pool experiment](POOL_GUARD.md) adds a bounded duplicate. They run through the live observer in [build/watch](../tests/watch.cpp). The main CLI, recorded traces and prior scheduling studies keep cyclic allocation.

## Earlier can be worse

Compare **Early wins** with **Early loses**. Both show exactly the same events through the issue at clock 8 for each policy. READY repeats 11001 and resets occur at 4 and 5. Pool takes 17 clocks in the first case and 82 in the second. Wrap takes 78 in both. A second slow window delays the read at 8, which Wrap avoids by waiting. On 194 paired inputs, Pool switched from faster to slower than Wrap.

The **Worst loss** example costs Pool 60 extra clocks. READY repeats 10000, resets occur at 3 and 5 and the delay is 64. Pool issues at 8 and 9, so both requests are due at 72. Wrap waits for a cancelled reply to transfer at 10, issues outside the slow window and publishes in 33 clocks. Pool takes 93. This is why the default is unchanged.

## Reproduce the evidence

Run from the project directory with a C++17 compiler, Make, Python 3.10+ and Node.js.

```sh
make build/watch build/wire-test
./build/wire-test
printf '2 64 00001 5 9 pool double\n2 64 00001 5 10 pool double\n' | build/watch
python3 -B -m unittest discover -s tests -p test_allocation.py -v
python3 -B examples/allocation_study.py --check
node tests/allocation.cjs
```

Append a policy (cyclic, whole or pool) and pattern (single or double) to the five [original inputs](WATCH.md). Omitting both selects cyclic and single. Single delays reads issued at 3 and 4 to clock 3 + D. Double also delays reads issued at 8 and 9 to clock 8 + D. Every other read becomes eligible after one clock.

The [Python calendar](../verify/watch.py) derives events from the input. It subtracts in-flight and uncollected addresses from the full address set, independently of the C++ slot table. Each run checks the event order, payload, slot ownership, idle edges, final sum of −30,728 and post-publication drain. The C++ driver also repeats each run without the observer. The [viewer test](../tests/allocation.cjs) checks every clock position in six replays.

The [paired study](../examples/allocation_study.py) uses the same six delays, 31 READY words, five first resets and nine reset spacings in both panels. Across four schedules that yields 66,960 observed runs and 2,480,458 clocks including drain.

| Pattern | Schedule | Total clocks to publish | Total clocks through drain |
| --- | --- | ---: | ---: |
| Single | Wrap | 317,826 | 317,826 |
| Single | Whole | 225,073 | 288,024 |
| Single | Pool | 225,071 | 288,022 |
| Single | Three | 225,071 | 288,022 |
| Double | Wrap | 332,787 | 340,018 |
| Double | Whole | 290,513 | 326,678 |
| Double | Pool | 254,613 | 317,282 |
| Double | Three | 243,128 | 314,586 |

Against Wrap on Double, Pool published earlier on 2,601 inputs, tied on 5,556 and lost on 213. [Paired results](../examples/allocation_pairs.csv) give savings in clocks (baseline minus candidate), with witness fields D, READY and both reset indices. [Totals](../examples/allocation_totals.csv) sum equally weighted synthetic inputs.

These comparisons cover a four-term signed INT8 dot product on one processing element with two interruptions. A pool needs address selection and routing across tags. Four logical slots instead of six does not imply a proportional reduction in chip area. Physical timing, power, synthesis and RTL equivalence remain open.
