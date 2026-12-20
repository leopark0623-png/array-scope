# How much memory keeps the previous result available?

[Open the clock viewer](../retention.html) · [Synthetic inputs](../examples/retain.txt) · [Model](MODEL.md)

An output reader should be able to keep using the last complete matrix while another job writes a new one. A reset during that write must cancel the update without publishing a mixture of the two matrices. This experiment follows the input panels and both output banks on a single clock.

## Try the commit race

Choose **92 · Commit edge** in the viewer. Step from **Before reset** to **Reset**. All 48 bytes of the update have arrived, but reset wins the publication handshake. The original 24 bytes survive until a different 32-byte result commits on clock 134. Now choose **93 · Too late**. The update committed on clock 92 and the run already ended. Moving reset by one clock changed the result shape.

| Requested reset | Pending bytes discarded | Peak live bytes | First peak clock | Sum of separate maxima (B) | Final commit clock | Final output |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 33 | 0 | 68 | 73 | 80 | 74 | 4 × 2 |
| 70 | 31 | 76 | 69 | 88 | 110 | 4 × 2 |
| 92 | 48 | 87 | 91 | 104 | 134 | 4 × 2 |
| 93 | 0 | 87 | 91 | 120 | 92 | 3 × 4 |

All numbers come from synthetic C++ simulations. Clocks start at zero. The final row shows why separate high-water marks can mislead. The 48-byte matrix reaches its largest pending size before it becomes visible. Adding both maxima counts that matrix twice and gives 120 B across all four categories. The largest simultaneous total is 87 B.

## Reproduce from the project root

```sh
make
./build/arrayscope --resume 1 --replace 1 --trace 1 --retain 1 \
  --audit-output 1 --size 2 --order snake --cache 3 --stage 6 \
  --bandwidth 3 --read-ready 01 --write-ready 01 --commit-ready 001 \
  --reset-at 70 --capacity 96 < examples/retain.txt
python3 -B examples/retain_study.py
python3 -B -m unittest discover -s tests -p test_retention.py -v
make check
```

Change the capacity to 95. The program exits with status 2 and emits no JSON. Even an immediate cancellation has to pass admission for the complete workload.

## Two sizes answer different questions

**Fixed allocation** determines admission. Each job supplies M, K, N and two signed byte matrices. The first, update and retry shapes are 2 × 2 × 3, 3 × 3 × 4 and 4 × 2 × 2. Each output element needs four bytes.

- Bank A holds the first result (24 B). Bank B fits the larger of update and retry (48 B). The two writers never overlap.
- A slot must fit the largest A or B panel across all three jobs, including an unused retry. A job needs up to `K × min(P, max(M, N))` bytes per slot for mesh width P.
- Three slots of 6 B each and 6 B of staging bring the requirement to **24 + 48 + 18 + 6 = 96 B**. The fixed partition avoids runtime allocation at the cost of slack on smaller jobs.

**Live payload** measures valid bytes immediately after each edge. Take the maximum of `visible_bytes + pending + cache_bytes + fill` over time. At clock 69 the values are 24 + 31 + 18 + 3 = 76 B. Only 24 B remain on clock 70. The retry begins on clock 71.

Cache bytes include idle resident lines and accepted prefixes in active slots. A staged prefix moves into the cache when promoted. An unaccepted beat adds no payload. The pending count covers stored bytes. The separate `reserved_bytes` field gives the active writer's full output size and already includes those bytes. Cache contents expire on commit or reset. A successful commit exchanges visibility in one edge.

## Contract and independent checks

Read all three jobs in order. Generation 0 commits first at clock 32 in this example. An earlier reset or a reset on that first commit is invalid. Generation 1 starts with a cold cache while absolute readiness masks continue. If reset interrupts it, generation 2 starts cold on the next edge. A reset after completion has no effect. The [sink](../src/sink.hpp) retains the prior publication across abort. The [stream](../src/stream.hpp) checks its contents at cancellation and before the next commit.

JSON includes `initial` and final `c`. The final transaction reports only the last published size in `committed_bytes`. Total `stats.write_bytes` includes the first result, discarded bytes and the final result. The clock 70 case writes 24 + 31 + 32 = 87 B over the entire run. This cumulative traffic differs from peak occupancy. The `footprint` object records both bank sizes, slot size, required capacity and peak live bytes.

The [Python checker](../verify/retention.py) constructs absolute-time event schedules, derives residency from tag recency and accepted packets, computes signed products and checks every frame. With optional `--audit-output 1` it also checks global byte addresses and values. The [regression](../tests/test_retention.py) moves reset across all 61 positions from 33 through 93, exercises single-word banks, rejects altered counters and compares PE registers on 96 seeded workloads. The [viewer data](../examples/retain.js) regenerate from four checked traces.

The accounting covers modeled payload only. It excludes tags, control, arithmetic registers, the offered beat latch, source matrices, host scratch space and diagnostics. Visibility models a readable snapshot without reader traffic or port contention. The experiment gives no synthesis area, physical SRAM size, device timing or RTL equivalence result.
