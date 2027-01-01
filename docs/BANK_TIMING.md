# When a one-clock read costs seven clocks

A two-bank output packer can issue its next pair while the previous pair returns. Whether this saves time depends on when the receiver is ready. In the example below, a pipeline saves four clocks with an always-ready receiver. In another case it misses the same window as the slower design and saves nothing.

[Download the ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [the timing inspector](../bank-timing.html). Select **Hide the gain** and inspect clock 14. Then try **Miss two windows**. Step through clocks 15 to 18 and compare the first acceptance with the first serial offer.

## Reproduce

From the project root with Make, a C++17 compiler, Python 3 and Node.js, run

```sh
make bank-timing-check
python3 -B examples/bank_timing.py
```

The [example](../examples/bank_timing.py) multiplies a four-element column by a three-element row. The 4 × 4 mesh emits twelve signed 32-bit results in two 24-byte transfers. All three runs use the same inputs, reset at clock 0, parallel input and output, split-word reuse, and an always-ready commit. The write-ready mask repeats from clock 0, leftmost bit first. Counts include setup and the commit edge.

| Layout | Ready | Immediate | Serial | Pipeline | Serial → pipeline acceptance clocks |
|---|---|---:|---:|---:|---|
| Stripe | 1111111 | 18 | 24 | 20 | 16, 22 → 14, 18 |
| Stripe | 0000111 | 20 | 27 | 27 | 18, 25 → 18, 25 |
| Stripe | 1000000 | 23 | 30 | 23 | 21, 28 → 14, 21 |
| Linear | 1111111 | 20 | 28 | 22 | 18, 26 → 15, 20 |
| Linear | 0001000 | 26 | 40 | 26 | 24, 38 → 17, 24 |

**One extra edge can miss a window.** With Stripe and `0000111`, immediate reads make the first offer at clock 13, the last ready edge in that period. The pipeline offers at 14 and serial at 16. Both wait until 18. Their next transfers both fire at 25. The pipeline finishes seven clocks after the immediate reference.

**A larger gain can come from the same mechanism.** With Linear and `0001000`, the pipeline makes its first offer at 15 and catches clock 17. Serial first offers at 18 and waits until 24. Its next offer at 32 has just missed clock 31, so it waits until 38. Two missed windows account for the 14-clock difference.

Across all 127 nonempty seven-bit masks, pipelining beats serial in 100 Stripe cases and ties in 27. Linear improves in 127 cases, including three with a 14-clock gain. These are within-layout comparisons for one workload. Linear has more bank conflicts here and therefore more time that overlap can recover.

## Model contract

Use the [banked capture](OUTPUT_BANKS.md) with `--pack-banks linear|xor|stripe` and `--pack-ports reread|reuse`. Omit `--bank-timing` for the original immediate reads. Choose `--bank-timing serial` or `--bank-timing pipeline` for the two registered designs.

The [C++ window](../src/stream_pins.hpp) copies up to two tagged words into response slots at issue. It moves the data into the collection buffer on the next clock. Serial dedicates that edge to delivery. Pipeline can also issue another pair on that edge. The final delivery can feed an offer immediately. A transfer needing G fresh read groups takes G collection clocks for immediate reads, 2G for serial and G + 1 for pipeline, before any extra wait for acceptance. A transfer entirely from a retained word uses one offer edge in every mode.

For example, the first Stripe transfer issues words 0 and 1 at clock 11. At 12, the pipeline receives both and issues 2 and 3. At 13 it receives 2 and 3 and issues 4 and 5. The first offer is ready at 14. A held offer freezes all output reads. Nothing from the next transfer is requested before acceptance. The [stream controller](../src/stream.hpp) still allows input prefetch during collection.

Each registered mode adds capacity for two 32-bit responses, eight payload bytes in total, plus control. The comparison assumes the bank can sample an address every clock, a fresh response can feed the packer on its delivery edge, and the parallel snapshot has no extra latency. Physical routing, control timing, synthesis area, RTL equivalence and measured performance remain open.

## What is checked

- The [independent calendar](../tests/test_stream.py) computes the minimum legal groups for each byte interval. The [trace checker](../tests/pin_reference.py) works backward from the predicted first offer to identify issue and return clocks. It checks returned data against the mathematical product before serialization.
- `bank_reads` records issue. Registered runs add `bank_returns` rows containing [return clock, issue clock, generation, tile, word, bank, address, PE, unsigned 32-bit payload]. The buffered count in `collections` includes same-edge deliveries. A return-only edge has two idle issue ports. Reset has priority over both delivery and issue. A cancelled request remains visible in the issue log.
- [Boundary and random tests](../tests/test_bank_timing.py) exercise all three placements, both channel policies, one-byte transfers, backpressure, replacement and the 256-word tile. The [sweep](../tests/timing_sweep.py) checks 762 model runs. Regenerate stored data with `python3 -B tests/timing_sweep.py --write`. The [Node test](../tests/bank_timing.cjs) checks the controls and 7,080 selected clock positions in a simulated DOM.
- The [fault test](../tests/return_fault.py) duplicates the first registered payload into the second slot in a temporary build while preserving both request tags. All original sums are zero. Of 119 reset positions across four configurations, 71 let the wrong source arrive. Only 56 let it reach a packed byte. In the other 15 cases reset intervenes after delivery and before the first offer. No final matrix changes. This is why the checker observes the return boundary even for cancelled work.

[Back to ArrayScope](../README.md)
