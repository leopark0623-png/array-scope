# When the earlier read finishes later

Open [Collection timing](../collection.html) from the extracted [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). Choose **Equal reads · 10 clocks lost**. Both schedulers issue five reads across two interrupted jobs. On the final job, packet 8 reaches the array at clock 43 in both runs. Packet 9 arrives at 45 under Reserve and 54 under Greedy. Select each bar to see the clocks.

## How one clock changes the result

The [shared return port](SHARE.md) carries original replies and two delayed copies. Reserve leaves the port to the copies. Greedy can serve an original if it can still guarantee both copy deadlines. Both runs have two credits and the [same ten reply IDs](REUSE.md).

| Clock | Reserve | Greedy |
| ---: | --- | --- |
| 20 | Discards a copy | Collects an original |
| 21 | Discards another copy | Issues a read in a slow window |
| 22 | Issues the corresponding read at normal latency | Discards a copy |
| 23 | Reset cancels outstanding reads | Same reset |
| 24 | Drops the reply to the clock 22 read | The clock 21 read remains outstanding |
| 34 | Collects the first useful packet | Drops the reply to the clock 21 read |
| 44 | Issues packet 9 | Waits for an ID |
| 53 | Issues the first read of the second tile | Issues packet 9 of the first tile |

The two requests use tag 1, slot 0, sequence 0. The cancelled reply still starts a 20-clock reuse timer at acceptance. Reserve can issue that ID again at 44. Greedy must wait until 54 for that ID and uses a different ID at 53. One extra credit wait and nine extra reuse waits account for the **105 → 115** publication clocks. With the delay parameter reduced from 13 to 4, both finish at 105. The [automated test](../tests/test_collection.py) also checks the transition at delay 5.

Choose **Early lead · late finish** for the one-PE counterexample. Reserve collects at 17, 18, 19 and 20. Greedy collects at 15, 16, 17 and 25. READY is high throughout. The first three packets arrive sooner, yet the last packet determines publication.

## Run the comparison

Use C++17, Make, Python 3.10+ and Node 18+ in the project directory.

```sh
make build/watch
build/watch <<'CASES'
2 13 1111011 9 23 pool double 20 1 11 1 early 1 2 extra 9 mesh
2 13 1111011 9 23 pool double 20 1 11 1 greedy 1 2 extra 9 mesh
CASES
python3 -B -m unittest discover -s tests -p test_collection.py -v
python3 -B examples/collection_study.py --check
node tests/collection.cjs
```

The [C++ capture](../tests/watch.cpp) accepts an optional final `mesh` after `extra M` with earlier-release service. Each `end` line gives elapsed clocks followed by all nine output values in row-major order. The [Python calendar](../verify/watch.py) builds packets by grouping skewed input lanes, checks each edge and computes the output with integer dot products. It compares issued IDs, payloads, backpressure, cancelled replies, both discarded copies, in-order collection, publication and any remaining traffic. The model also repeats each run without the observer.

## Workload and clock accounting

A 2 × 2 systolic array multiplies signed INT8 matrices of shape 3 × 8 and 8 × 3. Output tiles follow a snake path with shapes 2 × 2, 2 × 1, 1 × 1 and 1 × 2. The two-panel cache keeps one panel across each boundary. A four-byte bus loads panels in 8, 2, 2 and 4 clocks respectively. There is no prefetch. Four banks per operand avoid intra-packet conflicts for this layout.

The four tiles need 9, 9, 8 and 9 packets. Number them from 1 in collection order after the final reset. Matching by tag alone would align different reads after wrap. For each completed job, elapsed clocks after the final reset equal

- 16 load clocks, 35 issue clocks, one array flush clock, nine store clocks and one commit clock
- plus blocked issue clocks classified in priority order as full credits, no physical address or quarantined ID
- plus the interval from the last issue to the last collection in each tile.

The [study](../examples/collection_study.py) checks this sum for each admitted schedule. The dot product instead has two load clocks, four issues, one store and one commit. Costs in the explorer are signed differences, Greedy minus Reserve. They describe where time was spent. Changing one decision can affect several terms.

## Results and limits

| Workload | Admitted / attempted | Greedy faster / tied / slower | Reserve clocks | Greedy clocks |
| --- | ---: | ---: | ---: | ---: |
| One PE | 3,046 / 3,420 | 1,817 / 1,167 / 62 | 98,884 | 91,971 |
| Four PEs | 2,870 / 3,420 | 416 / 2,298 / 156 | 378,050 | 377,919 |

In 44 of the 62 one-PE losses, Greedy collected the first packet earlier. At the first lag, its port was idle in 35 cases, dropping cancelled reads in 15 and discarding copies in 12. The 156 mesh losses include 12 with equal read counts in both interrupted jobs. Their existence rules out a simple explanation based only on extra reads.

Each workload uses the [second grid](REUSE.md) of masks, latency parameters and reset choices. For the mesh, shift resets by 6 and 12 clocks respectively to account for the longer cold loads. Shift the paired slow issue edges from 3–4 to 9–10 and from 8–9 to 20–21. A window starting at W schedules both reads for W plus the delay parameter. READY retains its absolute phase. Admission requires a service guarantee and is identical within each pair. Different admission sets, timing and matrix shapes prevent a direct speedup comparison across workloads.

[All outcomes](../examples/collection.csv) include rejected counts and sums over admitted runs. The cost columns cover losses only. [Loss details](../examples/collection_losses.csv) record the first differing packet, its signed timing delta, the first packet collected later and Greedy's port action at the matching Reserve clock. The offline viewer deliberately shows only losses. These synthetic schedules give no hardware frequency, area or general throughput estimate.
