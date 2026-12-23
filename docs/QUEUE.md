# When doubling the link width adds 22 clocks

With a two-entry FIFO and Greedy scheduling, increasing the payload width from two to four bytes per clock reduced total publication time by **6.64%** on the matched panel. In 17 of 891 cases it made the job slower. The worst case took **142 clocks instead of 120**.

![Clocks to publication for nine positions of a two-clock slow window](../examples/queue.svg)

## Reproduce the reversal

From the extracted [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), use Make, C++17 and Python 3.10+.

```sh
make build/watch
build/watch <<'CASES'
2 37 1010110 9 23 pool double 20 1 11 1 greedy 3 2 extra 9 mesh shift 1 fifo 2 2
2 37 1010110 9 23 pool double 20 1 11 1 greedy 3 2 extra 9 mesh shift 1 fifo 2 4
CASES
python3 -B -m unittest discover -s tests -p test_queue.py -v
python3 -B examples/queue_study.py --check
```

Check the two `end` lines. Both give the same nine signed results. Clock numbers start at zero and events precede their clock delimiter.

| Clock | Two bytes per clock | Four bytes per clock |
| ---: | --- | --- |
| 20 | First half of a four-byte reply crosses the link. A copy takes the return port. | The original finishes serialization and holds the return port while READY is low. |
| 21 | The copy transfers. Both read credits are occupied. | The original transfers and frees a credit. A new read enters the slow window. |
| 23 | Reset cancels outstanding reads. The memory link still transmits two bytes. | Reset cancels the slow read. Its queue entry remains occupied. |
| 32 | The replacement issues its first read. | The replacement issues behind the cancelled read. |
| 33–57 | The first useful packet reaches the mesh at 33. | Both entries are occupied. The sender records 25 consecutive queue waits. |
| 58–60 | The second tile is underway. | The stale head transfers at 58. The first useful packet reaches the mesh at 60. |

The wide link saves time later, so the 27-clock difference at the first collection becomes 22 clocks at publication. Change both inputs to `shift 2` and the wide link wins **114 to 120**. Only the second slow window moved. The [window sweep](../examples/queue_window.csv) holds the other parameters fixed. A missing pair of bars indicates that the two-copy deadline could not be guaranteed.

## Memory contract

The [capture driver](../tests/watch.cpp) extends the existing [four-tile mesh](COLLECTION.md) with `shift P` for double-window inputs. P ranges from −4 to 4. The first window stays at 9–10. The second begins at W = 20 + P. Both reads issued at W or W + 1 become available for serialization at W plus the configured delay. Other reads are available one clock after issue.

Append `fifo D B` to enable the [finite memory link](../src/stream.hpp). D and B each range from 1 to 4. Omitting the FIFO preserves the previous independent due-time model, in which a later ready read can overtake an older one. The CSV uses zeroes for that control.

- D counts accepted reads awaiting an original reply handshake. A completed packet retains its entry under backpressure. A cancelled request leaves only when its stale reply transfers. Copies use the shared return port and bypass the serializer.
- The link transmits up to B valid INT8 lane bytes per clock in issue order. Packets cannot share a beat. A head waiting for its source blocks later packets. Completed packets can wait for READY while the link works on a later entry. A consumer reset suppresses return service and issue for that edge. Memory keeps running.
- For a packet of N bytes, serialization begins at the later of source availability and the prior packet's last beat plus one. The last beat occurs at start + ceil(N/B) − 1. The return port may present the complete packet on that edge. A successful original handshake frees capacity before the next issue decision on the same edge.
- `beat n d` reports bytes moved and occupied entries before return service. `wait queue` means credits were available but all D entries were occupied. The classification priority is credit, queue, physical address, then ID reuse. Simultaneous constraints cannot be priced independently from these counters.

The [Python reference](../verify/watch.py) advances a deque one beat per clock and keeps unfinished requests separate from completed entries. It checks the capture line by line, including reset edges and the nine dot products. The [study](../examples/queue_study.py) separately reconciles byte counts, capacity, discarded copies and final-job clock accounting. [Tests](../tests/test_queue.py) include corrupted beat sizes, credit stalls, consecutive resets, invalid widths and a rejected deadline.

## Comparison on common inputs

The panel crosses 22 READY masks (all high plus the rotations of 1111011, 1111000 and 1010101), delays 5, 13 and 37, reset pairs (9, 23) and (12, 24), and nine shifts. Each of the 1,188 inputs runs under Reserve and Greedy with six memory configurations. Both policies must agree on admission within a configuration. Timing comparisons use the 891 inputs admitted everywhere. Each row gives its own rejection count before taking that intersection.

| Entries | Bytes/clock | Rejected | Reserve clocks | Greedy clocks | Greedy queue waits |
| ---: | ---: | ---: | ---: | ---: | ---: |
| Independent | — | 65 | 101,104 | 101,360 | 0 |
| 1 | 4 | 271 | 100,352 | 101,442 | 15,875 |
| 2 | 4 | 285 | 101,712 | 102,806 | 2,546 |
| 4 | 4 | 285 | 102,180 | 102,998 | 0 |
| 2 | 2 | 285 | 109,396 | 110,117 | 2,525 |
| 2 | 1 | 295 | 140,023 | 140,036 | 2,235 |

At four bytes per clock, increasing depth from two to four removed every recorded queue wait yet increased total Greedy time by 192 clocks. It improved 22 runs and slowed 67. Four physical reply slots already bound outstanding requests. Two active credits limit the live job, but old requests can survive reset. More space changes issue timing, including which requests enter a slow window.

The earlier equal-count effect persists. With depth one and width four, six Greedy losses had the same issue counts as Reserve in both interrupted jobs. With depth two and width four there were none in this sample. See the [totals](../examples/queue.csv), [phase breakdown](../examples/queue_phase.csv) and [paired changes with exact inputs](../examples/queue_changes.csv). In the change table a win means the larger configuration finished earlier under Greedy.

These are synthetic INT8 simulations with ten reply IDs, two credits and one small matrix shape. The link models payload serialization, excludes framing overhead and assumes a separate return handshake. The fixed slow windows are deliberately adversarial. Different shifts can yield different admission sets. Neither aggregate savings nor the largest loss is a hardware prediction or universal bound.
