# Pick a tile order before memory responds

[ArrayScope](../README.md) · [Deadline lab](../uncertainty.html) · [Python search](../robust.py) · [Offset table](../examples/uncertainty.csv)

Suppose a controller must issue a fixed sequence of tiles. The port grants reads and writes periodically, but the job can arrive at any point in that pattern. An order that is fast in a single trace can miss a deadline after a one-clock shift. How many bytes of staging would make timing less sensitive to the order?

## Try the lab

Open the extracted HTML with its examples directory. Leave staging at zero and click **307**, then **309**. At offset 9 the chosen order takes 307 and 297 clocks respectively. The looser deadline allows a route that does better at this particular offset. Now click **300** and switch the buffer from 6 to 12 to 18 bytes.

The [synthetic input](../examples/6x3x12.txt) multiplies a 6×3 matrix by a 3×12 matrix on a 4×4 array. There are six tiles in two rows, numbered from zero in row order. The cache holds four panels. One shared port carries up to six bytes per beat. Read readiness repeats 1001 and write readiness repeats 10000. Their joint period is 20 clocks. A one means a valid offer can be accepted. There are no compute holds in this example.

| Staged payload | Smallest achievable worst latency | Orders meeting 300 clocks at every offset | Minimum maximum gap |
| ---: | ---: | ---: | ---: |
| 0 B | 307 | 0 of 720 | 5 |
| 6 B | 304 | 0 of 720 | 5 |
| 12 B | 294 | 540 of 720 | 0 |
| 18 B | 294 | 720 of 720 | 0 |

The last column ignores the deadline. The best worst-case latency stops improving at 12 B. Another beat of storage makes 180 more orders feasible. In this workload all input panels are multiples of six bytes, so capacities between successive six-byte boundaries admit the same beats. The table counts payload only. It excludes cache data, control logic and physical area.

## A missed slot, replayed

Run these commands from the project root. Offset 9 rotates the read mask left by one bit and the write mask by four. The same job arrives at local clock zero in both runs.

```sh
make all
python3 robust.py 6 3 12 --cache 4 --bandwidth 6 --read-ready 1001 --write-ready 10000 --stage 12 --budget 300
for size in 12 18
do
  ./build/arrayscope --resume 1 --cache 4 --bandwidth 6 --stage "$size" \
    --read-ready 0011 --write-ready 01000 --path 0,1,5,2,3,4 --trace 1 \
    < examples/6x3x12.txt > "build/replay-$size.json"
done
python3 -c 'import json; print([json.load(open("build/replay-%d.json"%n))["stats"] for n in (12,18)])'
make check
```

Follow execution position 2, which holds tile ID 5 on this path. At clocks 74 and 75 the port accepts 6 B of A and the first 6 B of B. A 12 B stage is now full. It leaves the second half of B for demand service at clock 134. With 18 B, that last beat fits during computation at clock 78. The earlier read moves the first accepted store for tile 5 from clock 146 to 141. The job finishes in **297 instead of 302 clocks**. Both runs read 78 bytes and write 288. [The regression](../tests/test_robust.py) checks the beat, the store slot, peak payload and final clock count.

## Three objectives, three decisions

For a fixed buffer and start offset s, the reference O(s) is the fastest time across every route. For a fixed route p, regret is its elapsed time T(p,s) minus O(s). It measures how many extra clocks that route spends compared with knowing the offset in advance.

| With no stage | Fixed order | Offset 0 | Worst latency | Maximum regret | Mean clocks |
| --- | --- | ---: | ---: | ---: | ---: |
| Optimize offset 0 | 0 3 1 5 2 4 | 301 | 312 | 15 | 305 |
| Minimize worst latency | 0 4 3 1 5 2 | 306 | 307 | 10 | 303 |
| Minimize worst regret | 3 4 0 1 5 2 | 306 | 309 | 5 | 302.5 |

All three read 54 bytes. The last order gives up five clocks at offset zero. Its maximum regret is ten clocks smaller than the first order's, yet its worst latency is two clocks higher than the second order's. A deadline and a bound on regret answer different questions.

The CLI reports the three objectives, the minimum-mean order and a constrained order. With a budget D, discard routes whose worst latency exceeds D, then minimize maximum regret. Compute the reference over all routes before filtering. If none fit, the constrained result is null. Break ties by total elapsed clocks across offsets, input bytes, then lexicographic path. Nominal and per-offset winners use only bytes and path to break latency ties. The mean weights all offsets equally. The deadline and regret guarantees require no probabilities.

## Search and checks

The [known-phase model](PHASE.md) computes each transition. The new search walks all permutations depth first. For a prefix, keep a vector of absolute clocks initialized to the possible offsets. Cache tags and input traffic depend only on the prefix. Entries with the same clock modulo the joint period share a transition duration, since both ready masks repeat and the holds are local to each tile. Add that duration to each entry's original clock and subtract the starting offset after the final store. This preserves absolute elapsed times even when several starts converge to the same phase. No routes are pruned.

The exact search stores one latency vector per permutation. For n tiles and joint period P the table needs n! × P latency entries plus paths. It rejects more than eight tiles or one million route/offset pairs. The browser reuses identical vectors with a dictionary and keeps all 720 path IDs.

[The C++ driver](../tests/enumerate.cpp) runs every permutation on the mesh and checks each output with a direct matrix product. The Python test rotates the masks explicitly and compares all **57,600** demo combinations against both the absolute-clock search and decoded browser data. A second case adds holds, partial staging and masks of length six and four, giving 8,640 combinations over 12 joint offsets. Two single-tile cases check the cold start. The [viewer test](../tests/uncertainty.cjs) compares 2,400 selections with the generated table.

These are simulated clocks with known periodic patterns and an unknown common start. Independent changes in service rate, unbounded stalls, resets, replacements, dynamic reordering and explicit commit latency are outside this search. There is no hardware timing or RTL equivalence claim.
