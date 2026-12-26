# Why removing one reset at a time gets stuck

A retry policy can delay both outputs of a matrix accelerator. Which resets are necessary to reproduce the delay? With four reader resets, deleting any **one** of them eliminates the joint slowdown. Deleting **three** leaves a single reset that reproduces it.

[Toggle the four resets offline](../trace-reader.html#subsets) after extracting the project. Choose **Original**, clear one box, then choose **Shortest**. The tables show absolute times. The plot subtracts Eager from Spare.

![All sixteen subsets with differences for matrix publication, last delivery and joint completion](../examples/reset_subset.svg)

## Reproduce the smallest input

Use a C++17 compiler, Make and Python 3.10 or later. The last command also uses Node.js. From the project root run

```sh
make build/coupled
python3 examples/reset_subset.py reduce spare 4 79 77 0000001 19 67 136 143 > build/spare.json
python3 examples/reset_subset.py check build/spare.json
python3 examples/reset_subset.py reduce spare 4 79 77 0000001 67
make reset-subset-check
```

After `reduce`, specify the policy (`head`, `spare` or [`cooldown`](COOLDOWN.md)), physical reader IDs (2–4), first and retry latencies (1–256 clocks each), a repeating readiness mask (1–32 bits with at least one grant), then 1–8 strictly increasing reader reset edges. The seed must take longer than Eager to finish jointly. Keep leading zeros in the mask. Reader edges start at zero and advance through stalls. Deletion never shifts another reset, changes the mask phase or removes a producer restart.

All inputs use the [four-job signed workload](TRACE_BUDGET.md), two ring words and two live response credits. [Spare](RETRY_GUARD.md) can postpone a younger read when cancelled requests still occupy IDs. The table compares elapsed clocks, including the final edge.

| Reader reset edges | Matrix, Eager → Spare | Last delivery, Eager → Spare | Joint, Eager → Spare | Same rankings? |
|---|---:|---:|---:|---|
| 19, 67, 136, 143 | 301 → 304 | 336 → 343 | 336 → 343 | Yes |
| 67, 136, 143 | 301 → 297 | 336 → 336 | 336 → 336 | No |
| 136 | 178 → 178 | 224 → 259 | 224 → 259 | No |
| 67 | 217 → 220 | 252 → 259 | 252 → 259 | Yes |
| None | 178 → 178 | 217 → 217 | 217 → 217 | No |

**Follow edge 67.** Two cancelled reads still occupy IDs. Both policies retry record 0 on edge 68. Eager issues record 1 on edge 69 with the last free ID. Spare waits until edge 91, one edge after the first stale return. Record 1 reaches the sink on edge 153 versus 174. This delay partly overlaps other work. The final read launches on edge 171 versus 174. With 79 clocks of service it returns on edge 250 versus 253. The sink accepts on edges 6, 13, 20 and so on. Missing edge 251 moves delivery to 258. A three-clock issue difference costs a whole seven-clock grant period.

## What the search proves

The [reducer](../verify/reset_subset.py) tries every subset in increasing size and then lexicographic edge order. It evaluates the seed once and reuses it. The [driver](../examples/reset_subset.py) runs the original three C++ policies per subset for Head and Spare. Cooldown requests compare just Eager and Cooldown. The independent checks reconstruct enabled producer clocks, the signed result, accepted words, physical ID ownership and sink handshakes. Any validation failure aborts reduction. A disagreement with the numerical reference cannot count as a timing match.

Each report includes the input and all subset rows. Within a row the first entry is Eager and the second is the selected policy. `clocks` records matrix publication, final delivery and joint completion. Joint completion also waits for physical replies. `issues` and `deliveries` give the useful launch and handshake edges by record. The seven entries of `signature` use −1, 0 and +1 for earlier, equal and later.

1. Compare the selected policy with Eager on each of the three clocks.
2. For Eager, compare delivery with publication, then joint completion with the later output.
3. Repeat step 2 for the selected policy.

Only three subsets reproduce all seven comparisons. The first match, `shortest`, has minimum cardinality. The `greedy` comparison repeatedly removes the earliest reset whose deletion preserves the signature. It stops at four resets here. Every three-reset subset fails, so reaching the smaller witness requires crossing a nonmatching schedule. The `check` command regenerates every row and rejects any changed timing, missing subset or incorrect winner.

## Try a different failure

```sh
python3 examples/reset_subset.py reduce head 4 89 33 001 35 46 76 83 124 141 > build/head.json
python3 examples/reset_subset.py check build/head.json
```

Here Head publishes the matrix earlier but finishes jointly later. Five of 64 subsets match. Greedy keeps four resets. The shortest keeps edges 35, 76 and 83, with publication at 183 → 165 clocks and joint completion at 228 → 252.

The guarantee covers deletions from the supplied edges only. The reducer preserves rankings, so the magnitude and internal cause can change. It stores all 2ⁿ schedules and caps the search at eight edges (up to 768 C++ executions before optional path analysis). The offline page uses the fixed four-reset example. These are synthetic software timing results. RTL behavior and hardware performance remain unverified.
