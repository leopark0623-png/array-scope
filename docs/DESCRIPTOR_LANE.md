# Does a second reply port pay off?

A descriptor tells the accelerator which matrix shape and tile depth to use next. After reset, outstanding partial-sum requests still have to drain. When their responses take the only return port, even a descriptor that is ready must wait.

[Open the offline comparison](../trace-reader.html#descriptor-lane) after extracting the project. The first slider replays all 12 regressions from the [bounded read experiment](BOUNDED_REPLY.md). The second changes the first write latency in a separate two-reset experiment.

## Change one resource

The default gives a due spill response priority over a tagged descriptor reply. With `--dedicated-replies`, an eligible edge can accept one of each. The descriptor port carries one additional 8-byte word plus control signals. It follows the same periodic ready mask. Each path still accepts at most one reply per enabled edge. Closed edges and resets cannot retire either response. The model keeps the same four spill slots, two read credits, two descriptor tags and 44-byte payload budget in the comparison.

This assumes parallel delivery at the receiver. It does not model upstream bus contention, routing, power, silicon area or the effect of an extra port on clock frequency. The change only affects tagged setup. Place the flag after tag and issue options and before `--reserve`. It cannot be combined with the half-duplex `--setup-port` model.

## Separate priority from bandwidth

The [experiment](../examples/descriptor_lane.py) runs 640 synthetic inputs under all four combinations. The signed 2 × 4 by 4 × 4 product uses depth two. After one reset the replacement negates the left operand. We vary the reset edge from 38 through 45, the grant period from 5 through 9, replacement write delay over 1, 4, 9 and 18, replacement read delay over 1 and 2, and trace capture delay over 12 and 64. Initial reads and writes have unit delay. Each comparison checks the same pre-reset events, arrivals and retirements of old requests across port configurations. Later requests can move as the job starts sooner.

| Spill selection | Shared clocks | Dedicated clocks | Earlier with extra port | Ties | Later | Dual transfers |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordered | 80,008 | 76,016 | 280 | 360 | 0 | 912 |
| Bounded read priority | 78,328 | 74,256 | 288 | 352 | 0 | 944 |

Clocks are summed through publication over all inputs. Dual transfers count edges with both replies accepted. At fixed bandwidth, changing from ordered to bounded retirement wins 160 times with either configuration. There are 468 ties and 12 losses on the shared port, then 480 ties and no losses with the extra path. These are matched outcomes on a selected grid.

### Why the five-clock loss disappears

Set reset to 45, mask to `10000`, replacement delays to 18 and 2, and capture delay to 12. All clock indices start at zero.

| Configuration | Old spill retirements after reset | Descriptor transfers | Install | Elapsed clocks |
| --- | --- | --- | ---: | ---: |
| Shared, ordered | 50 | 55, 60 | 61 | 107 |
| Shared, bounded | 50, 55 | 60, 65 | 66 | 112 |
| Dedicated, ordered | 50 | 50, 55 | 56 | 102 |
| Dedicated, bounded | 50, 55 | 50, 55 | 56 | 102 |

Bounded priority allows a read at 43 that the reset cancels. Its response still drains at 55 in both bounded runs. Only the shared run must postpone descriptor service. The extra port removes the contention while preserving the cancellation cost on the spill lane.

## A second reset moves the bottleneck

![Clock savings across first-write delays from 32 to 64](../examples/descriptor_lane.svg)

Keep bounded priority, reset at 35 and 50, and use `10000`. Give the first four writes delays of **d**, 32, 29 and 30. Later requests have unit delay. Only the final job negates the left operand. The first write issued at 21 still owns address zero after two resets. Its pair is `[92, -51]` and the replacement writes `[-92, 51]`.

| First delay | Shared publication | Dedicated publication | Dedicated address stalls | Clocks saved |
| --- | ---: | ---: | ---: | ---: |
| 32–49 | 127 | 107 | 0 | 20 |
| 50–54 | 127 | 112 | 5 | 15 |
| 55–59 | 122 | 117 | 10 | 5 |
| 60–64 | 122 | 122 | 15 | 0 |

At delay 60, the old write is due at 81. It retires on grant 85. Address checks use pre-edge ownership, so reuse starts at 86. The dedicated path installs at 61 and starts trying at 71. The shared path installs at 76 and first tries at 86. Both writes issue at 86 and both jobs finish in 122 clocks.

## Reproduce and inspect

From the project directory, use a C++17 compiler, Make, Python 3.10+ and Node.js.

```sh
make descriptor-lane-check
python3 -B - <<'PY'
from examples.descriptor_lane import replay, grants, install, fence, milestone
for j in replay():
    print(grants(j), install(j), j['publication_clocks'])
for j in fence(60):
    print(milestone(j))
PY
```

The [C++ model](../src/tagged_fetch.hpp) selects each reply on an edge. The [reference calendar](../verify/tagged.py) assigns service dates from issue records. A [handshake checker](../verify/descriptor.py) reconstructs tags and accepted words independently. A separate address audit follows ownership through both resets. [Directed tests](../tests/test_descriptor_lane.py) reject a missing simultaneous transfer, premature address reuse, unsupported flags and invalid saved plans. The check recomputes 2,560 one-reset runs and 66 two-reset runs and compares the bundled viewer data. The [viewer test](../tests/descriptor_lane.cjs) uses a DOM stub. All results are software simulations. RTL and physical timing remain unverified.
