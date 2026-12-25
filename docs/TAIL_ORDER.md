# When a skipped read changes the winner

[ArrayScope](../README.md) · [Inspect the four traces](../return-lane.html#order) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

A local hit removes a memory request. If memory assigns alternating delays of 1 and 11 clocks, should the next request inherit the skipped delay? The answer changes which partial-sum policy looks faster.

| Delay assignment | retain | first | unused |
|---|---:|---:|---:|
| Next bus request | **61 clocks**, 12 B | 72 clocks, 16 B | 72 clocks, 16 B |
| Same logical operation | 83 clocks, 28 B | **72 clocks**, 16 B | **72 clocks**, 16 B |

Bytes count external reloads. The first three writes take delays 1, 11 and 1 in both runs. Under `retain`, the second merge of pass two hits a clean copy. The next write takes 11 clocks by request number and 1 by logical position. That changes which writes are in flight when the next pass begins. Choose **Reverse the ranking** and inspect column 7.

## Reproduce

Run from the project root with a C++17 compiler, Make, Python 3 and Node.js. The viewer runs locally after extracting the ZIP. Its presets come from recorded traces.

```sh
make tail-order-check
make tail-order-sweep
```

The first command checks the model, negative controls, data and viewer. The second regenerates and compares all sweep rows in memory and exercises reset and replacement. To inspect one raw trace, run the following after building.

```sh
echo '1 6 5 2 140 1 1 1 -1 1 2 -3 4 5 -7 1 -15 -4 7 -13 -2 2 13 -7 4 15 -12 -1 10 -10 1 5 -15 -4 7 -13 -9 2 13 -7 4 8 -12 -1 10 -10' | ./build/split-k --refill dual --queue 6 1 00011 --posted unused 10 logical:14,38,10,1,21,1,15,1,5,5,1,1 00011 --lane rr
```

Expected output words are `[12, -152, -37, 16, -148]`. The run takes 94 clocks including the last response and reloads 16 bytes. Switch to `first` to obtain 86 clocks and 4 bytes. For the alternating example above, change both masks to `1` and use `1,11` or `logical:1,11`.

## The tail blocks a wider result

![Three retention rules with both timing assignments](../examples/tail_order.svg)

The 1 × 6 by 6 × 5 signed INT8 product uses three depth-two passes and INT32 partial sums. The data budget is 12 operand bytes, six 8-byte panel slots and ten 8-byte posted slots. One clean copy can occupy a spare posted slot. The panel delay is one clock. Both streams share a round-robin response lane. The first two output groups are 8 bytes each. The final word takes 4 bytes.

The [retention rules](CLEAN_PAIR.md) differ in which completed write gets that spare slot. Under logical timing in the raw example, the two policies below differ only in whether they skip already forwarded writes. Clock numbers start at zero.

1. At 35 the merge forwards write 0. At 38 `first` saves that write while `unused` discards it. At 39 the tail completes. Only `unused` takes it. A new write invalidates the older full pair in `first` on the same edge.
2. At 63 write 3 completes with a new full pair. The tail still occupies the slot under `unused`. That policy saves a 4-byte read at 66 but must reload 8 bytes at 75. The read holds up the next merge until after write 4 returns at 83, so another 8-byte read follows at 87.
3. Under `first` the only reload is the tail at 66. Write 3 supplies a local hit at 77. Write 4 is still pending at 80 and can forward. The two saved full reads outweigh the extra tail read.

## Change response order alone

The last two presets shorten the inner dimension to four and keep the data budget and layout. Writes issue at 13, 15 and 17. With delays (5, 5, 5) they complete in order 0, 1, 2. With (7, 7, 1) they complete in order 2, 0, 1. Both use clocks 18, 20 and 22. Every reload has delay one and no merge forwards a pending value.

When the tail arrives last, `retain` reloads 16 bytes and `unused` reloads 12. When it arrives first, the costs reverse. Both runs make two reloads and take 35 clocks. Counting requests alone misses the difference.

## Sweep and checks

For the six-term product, vary both alternating delays independently from 1 through 20 across masks [1](../examples/tail_order-1.csv), [0001](../examples/tail_order-0001.csv) and [00011](../examples/tail_order-00011.csv). Each of 1,200 settings has three policies and two delay rules. The twelve-entry tail counterexample is separate.

| Reload bytes for unused compared with retain | Fewer | Equal | More |
|---|---:|---:|---:|
| Serial | 881 | 173 | 146 |
| Logical | 942 | 155 | 103 |

Changing the delay rule strictly reverses the winner in **240 settings for bytes** and **304 for clocks**. Ties on either side are excluded from reversal counts. Equal-delay runs match across rules. These counts describe the chosen grid only.

- The [C++ controller](../src/posted.hpp) advances a periodic cursor on accepted external requests and local hits. It rewinds at reset. Physical IDs stay dense across resets. Pending requests keep their original due times. This cursor belongs to the synthetic timing source.
- The [Python reference](../verify/split_k.py) calculates position directly from the pass and spilled pair index. For G spilled groups, the first pass has G writes, each interior pass has 2G interleaved reads and writes, and the last pass has G reads. Scratch-resident groups occupy no positions. Matching logical positions assumes a fixed layout.
- The [lane audit](../verify/return_lane.py) checks service from observed transfers. The [example](../examples/tail_order.py) enumerates the operation plan, checks transfer widths and prefix products, and reconstructs writer identity. The [tests](../tests/test_tail_order.py) replay the surviving delays through the original interface and reject a mismatched timing rule.
- In the [restart bound](../verify/restart_bound.py), a one-clock logical hit advances the same phase as a serialized reload. The slower reload therefore bounds both paths. Serial timing still needs separate phase states. Tests include consecutive resets and clipped final passes.

The model fixes requested delays. Service still depends on contention and readiness. It estimates neither a DRAM delay distribution nor hardware frequency, power or area. The 140 bytes exclude control metadata and external memory. All measurements here are software simulation results on synthetic inputs.
