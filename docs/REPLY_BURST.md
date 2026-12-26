# How much can one reply port recover?

After reset, the accelerator must fetch two setup words while cancelled partial sums are still returning. Adding a [second reply path](DESCRIPTOR_LANE.md) helped in the previous experiment. Here the same port can give the descriptor a short turn before it drains another spill. The best choice depends on whether the trace reader can keep up.

[Replay the grants offline](../trace-reader.html#reply-burst) after extracting the project.

## A grant belongs to one source

The default still retires a due spill first. During tagged setup, `--reply-burst N` selects a descriptor when both heads are present and fewer than N consecutive descriptor words have transferred. N is 1 or 2. With only one offer, take it regardless of the counter. Count uncontested descriptor transfers too, saturating at N. A spill transfer clears the count.

Choose on the **first valid offer**, even on a closed edge. Keep that selection through backpressure. A later arrival cannot displace it. Reset cancels the selection and clears the count. Outstanding requests still drain, and stale words cannot install a job. A continuously offered head can lose at most one grant for a descriptor or N for a spill within uninterrupted setup. A waiting spill either already owns the lane or the counter eventually forces its turn. A spill win in turn restores descriptor priority. These bounds count grants. A closed mask, a frozen producer or repeated resets can extend elapsed time.

The model needs three selection states (free, spill, descriptor), a saturated count and selection logic. It relies on stable source heads. It adds no payload queue or second transfer on a grant. The dedicated alternative can accept an extra 8-byte descriptor word. Neither design has measured area, power or timing.

## Same signed product, different publication time

The [experiment](../examples/reply_burst.py) repeats the [640 inputs](DESCRIPTOR_LANE.md#separate-priority-from-bandwidth) under four port policies and two spill orders. Each multiplies a signed 2 × 4 matrix by a 4 × 4 matrix at depth two and negates the left operand on replacement. All runs have four spill slots, two read credits, two descriptor tags and a 44-byte payload budget. The comparison holds the pre-reset event stream fixed within each spill order. Post-reset spill retirement dates may change.

| Reply policy | Ordered total | Bounded total | Earlier | Tied | Later |
| --- | ---: | ---: | ---: | ---: | ---: |
| Spill first | 80,008 | 78,328 | 0 | 640 | 0 |
| Burst 1 | 79,320 | 77,640 | 80 | 560 | 0 |
| Burst 2 | 78,152 | 76,592 | 204 | 408 | 28 |
| Dedicated | 76,016 | 74,256 | 288 | 352 | 0 |

Totals sum elapsed clocks through result publication. The last three columns hold [bounded read priority](BOUNDED_REPLY.md) fixed and compare against spill first on each input. Burst 2 recovers 1,736 of the 4,072 aggregate clocks saved by the second port (42.6%). Burst 1 saves 688 clocks and avoids losses in this grid. Both reach their grant bounds in simulation. The grid weights every case equally and gives no guarantee for other traffic.

Holding the **port** fixed instead, switching from ordered to bounded spill selection slows 12 cases with spill first, 12 with Burst 1, six with Burst 2 and zero with dedicated replies. These counts answer a different question from the last column.

![Single port selections showing the grant at clock 60 going to S5 or D0](../examples/reply_burst.svg)

At reset 45, grant mask `10000`, replacement write/read delays 18/2 and capture delay 12, spill 3 owns the lane from 46. Descriptor tag 1 arrives at 48 and must wait until 55. At 60, Burst 1 serves spill 5 while Burst 2 accepts the last descriptor. Installation moves from local edge 66 to 61 and elapsed clocks drop from 112 to 107. Move reset to 44 and spill 5 already holds the lane at 46. Both policies now serve it at 50 and finish in 107 clocks.

## Two ways to misread the result

**Capture can erase an early start.** Reset at 38, use `100000000`, unit memory delays and capture delay 64. The single-entry trace reader holds the producer at installation. The four attempts all reach acceptance at elapsed edge 84.

| Policy | Local install | Producer cycles | Held clocks before publication | Elapsed clocks |
| --- | ---: | ---: | ---: | ---: |
| Spill first | 82 | 128 | 2 | 130 |
| Burst 1 | 73 | 119 | 11 | 130 |
| Burst 2 | 64 | 119 | 20 | 139 |
| Dedicated | 55 | 101 | 29 | 130 |

Burst 2 saves nine producer cycles but adds 18 held clocks relative to spill first. Counting only enabled cycles reverses the conclusion.

Across the 28 losses, all at capture delay 64, change only the trace storage. Compare Burst 2 with spill first **within each row**. Negative differences mean earlier completion. Joint completion includes draining the trace.

| Storage | Publication difference | Joint completion difference |
| --- | --- | --- |
| One word | +9 in 24 cases, +2 in four | Tied in 24, −7 in four |
| One word plus a staging entry | −9 in all 28 | Tied in 24, −7 in four |
| Two words | −9 in all 28 | −18 in all 28 |

For the example above, staging lets Burst 2 publish at 119 while the trace still finishes at 150. A second ring word lets it publish at 119 and finish the trace at 130. The staging entry can hold a pending record, while the extra ring word allows the writer to append it sooner. This follow-up deliberately selects the losses. It cannot establish a best storage configuration for the entire grid.

**Faster service can also change reuse.** Repeat the [two-reset sweep](DESCRIPTOR_LANE.md#a-second-reset-moves-the-bottleneck). At first-write delay 32, Burst 2 and dedicated replies both install at 61. The former keeps three partial sums and forwards one (`K K K Y`). The latter reloads addresses 2 and 4 (`K R R K`). Burst 2 finishes in 103 clocks versus 107. At delays 60 through 64, all four policies retire the old write at 85, issue the replacement at 86 and finish in 122 clocks.

## Reproduce

Use C++17, Make, Python 3.10+ and Node.js in the project directory.

```sh
make reply-burst-check
python3 -B - <<'PY'
from examples.reply_burst import replay, install
for case in [(45,'10000',1,18,2,12), (38,'100000000',1,1,1,64)]:
    for j in replay(case):
        enabled = [t for t,row in enumerate(j['coupled']) if row[19]]
        print(install(j), enabled[install(j)], j['cycles'], j['publication_clocks'])
        print([r for r in j.get('reply_mux',[]) if r[0]>case[0] and r[4]])
PY
```

Place `--reply-burst 1` or `--reply-burst 2` after `--tags` and any issue option, before `--reserve`. It excludes `--setup-port` and `--dedicated-replies`. The [C++ trace](../src/tagged_fetch.hpp) records each nonempty setup offer in `reply_mux` as [local edge, spill ID, descriptor tag, selected source, ready]. Missing heads use −1. Source 0 means spill, 1 means descriptor. Tags can be reused.

The [reference calendar](../verify/tagged.py) merges offer dates before rounding to a grant. The [interface audit](../verify/descriptor.py) reconstructs the selected IDs from issues and handshakes. The check recomputes 5,120 one-reset and 132 two-reset runs, 112 extra capture controls and the viewer examples. [Tests](../tests/test_reply_burst.py) exercise invalid modes, altered selections, missing observations and 1,600 seeded sequences with varied masks and resets. A [Node DOM stub](../tests/reply_burst.cjs) checks both reset positions, three trace configurations, all 33 delays and the saved SVG. These are software simulation results. RTL comparison remains open.
