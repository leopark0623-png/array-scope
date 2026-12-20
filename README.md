# ArrayScope

**Can two schedules have the same cache miss count and different runtimes?** This cycle-by-cycle C++17 simulator follows signed 8-bit operands across a systolic array. A Python planner searches for the cheapest order in which to compute the output tiles. An offline inspector lets you pause a multiply, follow an accumulator and see which panels stayed in the cache.

[Download project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) · [Engineering portfolio](https://github.com/leopark0623-png/engineering-portfolio) · [Model and trace format](docs/MODEL.md) · [Roadmap](docs/ROADMAP.md)

![Seven cache misses cost 161 input bytes in snake order and 126 in the optimal order.](examples/traffic.svg)

## Try the counterexample

1. Extract the ZIP. Open [index.html](index.html) in a modern browser. No server or dependencies are needed for the viewer.
2. Choose **5 × 7 · 7 × 10** with **2 panels**, and compare **Snake** to **Optimal**. The sequence numbers in the output grid change. Click a tile to jump to its first multiply.
3. Select an active processing element (PE) and use the arrow keys to see the next product enter its running sum. Toggle **Inject stalls** and scrub through a stall. The sum holds while the clock advances.
4. Switch to **8 × 8 · 8 × 12**. Increase the cache from two to four panels and watch which fixed schedule wins.

The viewer replays 32 stored C++ traces over two input shapes, two capacities, two stall settings and four orders. The CLI accepts other matrices.

<details>
<summary>Preview the offline inspector</summary>

![ArrayScope inspector at cycle 13 with PE (1,1) selected](docs/inspector.png)

</details>

## Reproduce the experiment

Use a C++17 compiler with integer `from_chars`, Make, Python 3.10+ and Node.js 18+ for the viewer tests. All tests use standard libraries. Run from this directory.

```sh
make check
python3 planner.py 5 7 10 --cache 2
./build/arrayscope --order snake < examples/5x7x10.txt
./build/arrayscope --path 3,0,2,1,4,5 --trace 1 < examples/5x7x10.txt > build/replay.json
python3 -c 'import json; print(json.load(open("build/replay.json"))["stats"])'
```

The CLI path uses zero-based **row-major tile IDs**. The planner reports origins as output coordinates. The inspector labels tiles by **execution position**, starting at one. For example, the first tile of the optimized path has ID 3, origin (4, 0) and label 1.

## Results

Synthetic inputs, 4 × 4 mesh, 8 bytes per cycle, no stalls. Each entry gives **total modeled cycles / input bytes**. All orders return the same output for each input pair.

| M × K × N | Panel slots | Row | Snake | Column | Exact minimum |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 × 7 × 10 | 2 | 115 / 175 | 113 / 161 | 115 / 175 | **108 / 126** |
| 5 × 7 × 10 | 4 | 109 / 133 | 109 / 133 | 105 / 105 | **105 / 105** |
| 8 × 8 × 12 | 2 | 164 / 256 | 160 / 224 | 168 / 288 | **160 / 224** |
| 8 × 8 × 12 | 4 | 156 / 192 | 156 / 192 | 152 / 160 | **152 / 160** |

In the first row, a full panel holds 28 bytes. The last row panel holds 7 bytes and the last column panel holds 14. The planner chooses to reload these short panels. Both snake and optimal incur seven misses. The optimized path cuts input traffic by **21.7%** and load time from 23 to 18 cycles. Computation still takes 65 cycles and stores take 25, so the end-to-end reduction is **4.4%**.

For the full tiles, column order goes from last place to first among fixed schedules as the cache grows. With four slots both A panels survive while advancing through B. Input traffic reaches the 160-byte compulsory minimum. See the [216-run sweep](examples/sweep.csv) for additional shapes and bandwidths.

## What is checked

- [Register model](src/model.hpp) moves operands one link per tick. [Independent checks](tests/test_model.py) place each product directly at its expected cycle and compute prefix sums with Python integers. Cases include all 65,536 signed byte pairs, a 128³ workload, edge tiles, stalls, invalid input and 72 seeded randomized configurations.
- [Planner](planner.py) minimizes cycles, then bytes and finally the sequence of tile IDs. [Exhaustive tests](tests/test_planner.py) compare six configurations against all 720 permutations each using a separate timestamp-based cache. [Replay tests](tests/test_path.py) feed optimal paths back to C++ on 24 randomized cases and reject incomplete or duplicate paths.
- [Inspector checks](tests/inspector.cjs) use a small DOM adapter to exercise selection, tracking and stepping across every stored trace. They check application logic only. The final stage of `make check` regenerates the synthetic inputs, graph, traces and sweep in memory and compares them byte for byte. Use `make demo` to rewrite those files intentionally.

## Scope

This is a model of one specified architecture. It serializes transfers and compute, counts cache slots in panels and injects deterministic global holds. Exact planning stops at eight output tiles. It provides a small reference case for evaluating larger schedulers. All timing numbers are simulated. RTL equivalence, physical power, area and device throughput remain unmeasured.
