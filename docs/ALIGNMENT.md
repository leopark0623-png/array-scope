# When a common clock shift misses the slowest start

[Open the timing map](../alignment.html) · [Synthetic input](../examples/blind.txt) · [Planner](../alignment.py) · [C++ enumeration](../tests/blind.cpp)

A memory controller has to choose its layouts before the first request. Its read, write and publication signals have known periods, but the starting positions can differ. Rotating all three signals together can miss an entire family of stalls.

Open the map with a commit window every five clocks and a **482-clock deadline**. Each policy chooses once for the whole grid. Click a cell to compare the same start under all three policies. Select a policy to jump to its slowest start. The dots mark the 30 starts reachable from the unshifted masks by advancing a common clock.

| Policy | Staging bytes across the three jobs | Retry wait | Worst over all 60 | Starts over 482 |
| --- | --- | ---: | ---: | ---: |
| Optimized for the dotted cells | 3 / 3 / 3 | 1 | 484 | 2 |
| One fixed layout optimized over all starts | 3 / 3 / 3 | 0 | 483 | 1 |
| Layouts optimized jointly over all starts | 3 / 0 / 3 | 0 | **482** | **0** |

All three use two cache slots. The last plan pays two clocks before the update and two more before retry. It disables staging for the update that will be cancelled. The change matters even with setup held constant. Using **1 B** during that update with the same switches, zero wait and the same other layouts raises the worst time to **484**. A third cache slot with zero staging during the update ties the winner. The planner breaks the tie by layout order.

## Where the clocks go

The start triple gives left rotations of the read, write and commit masks in that order. Clock indices start at zero. Elapsed time includes the final accepted commit.

* At **(0, 1, 1)** the masks become 001101, 10 and 00010. The common-shift plan resets at 283 and requests publication at 481. It has missed the opening at 478 and waits for 483, finishing in 484 clocks. The joint plan resets at 281 and requests at 477. It commits at 478 and finishes in 479.
* At **(4, 0, 2)** the fixed plan requests at 478, six clocks after the joint plan. It finishes in 483 clocks, against 473 for the joint plan.
* At **(0, 1, 3)** the fixed plan finishes in 477 and the joint plan in 482. Minimizing the maximum can sacrifice a faster individual run. This cell and (4, 1, 3) attain the joint bound.

The [previous workload](BLIND.md) uses a 2 × 2 array, row order, deterministic compute holds, a one-byte port and a 188 B limit. Two output banks reserve 176 B. The remaining 12 B allow six combinations of 4 B input slots and staging. Every run cancels on the edge after the fifth accepted update byte. Reset is tied to progress, so its absolute clock may vary. The original matrix stays visible until retry commits.

## Information available at launch

| Commit mask | Independent starts | Common-shift groups | Dotted optimum | Dotted policy on all starts | Group known before launch | One policy for all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 12 | 2 | 467 | 476 | 472 | **473** |
| 001 | 36 | 6 | 471 | 479 | 476 | **478** |
| 00001 | 60 | 2 | 473 | 484 | 479 | **482** |

The read and write masks have shortest periods 6 and 2. Advancing both by one preserves the parity of their offset difference. For the five-clock commit mask a common shift covers 30 triples per parity group. Optimizing separately gives 473 and 479 clocks. Reporting 479 for a controller that cannot distinguish the groups would understate its best achievable worst case by three clocks.

The [solver](../alignment.py) removes repeated mask copies and partitions the Cartesian product of offsets into orbits. Each orbit advances modulo the least common multiple P of the three periods. The [shared search](../blind.py) uses a separate service table per orbit. Its keys carry both orbit and position. Setup, reset and retry waits advance only the position.

At each cold boundary, retain the latest elapsed time at each key for a given policy. Future service from identical keys is identical for a common continuation. Normalize by subtracting **one maximum across all groups** and carry that value separately. Subtracting a different maximum in each group would lose their relative delays. For identical normalized maps and last layout, keep the smaller maximum, then fewer switches and earlier layouts. Try waits through P − 1. A longer wait repeats service and adds at least P clocks. Rank complete policies by worst time, switches, wait and layout sequence. Expand the winner to recover every reset and finish.

## Reproduce

From the project directory, run the following commands. Open the HTML locally with its examples directory intact.

```sh
make all build/blind
python3 -B examples/align_study.py
python3 -B -m unittest discover -s tests -p test_alignment.py -v
node tests/alignment.cjs
make check
```

For the missed window at (0, 1, 1), replay both policies directly. Inspect the final K offers and the transaction commit clock in the JSON.

```sh
window_case() {
  ./build/arrayscope --resume 1 --replace 1 --retain 1 --trace 1 --audit-output 1 \
    --size 2 --order row --cache 2 --stage 3 --capacity 188 --stalls 1 \
    --bandwidth 1 --read-ready 001101 --write-ready 10 --commit-ready 00010 \
    --later-splits "$1" --switch-cost 2 --reset-at "$2" --retry-wait "$3" < examples/blind.txt
}
window_case 2:3,2:3 283 1
window_case 2:0,2:3 281 0
```

The [regression](../tests/test_alignment.py) compares 216 layout sequences against the C++ stream model. It checks 12 × 6, 36 × 6 and 60 × 30 combinations of offsets and waits per sequence, **451,008 runs** in total. The driver derives reset by counting accepted bytes and checks signed products. Python checks each reset and elapsed time, the winning policies with three wait limits, and the group-specific optima. The [viewer data](../examples/align_study.py) comes from full C++ traces checked against the Python calendar. The [browser test](../tests/alignment.cjs) checks all policy and start selections.

This is a bounded three-job study with at most 128 distinct start triples, 32 layouts and the [input limits](PARTITION.md) of the allocation model. Workload, failure point, service patterns and setup cost are known. Only initial offsets are unknown. The bound excludes arbitrary jitter, further failures and policies that observe handshakes before choosing a retry. These are simulated clocks. Physical latency, synthesis cost and RTL equivalence remain open.
