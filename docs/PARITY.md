# When can three extra transfers finish earlier?

[ArrayScope](../README.md) · [C++ link](../src/stream.hpp) · [Experiment](../examples/parity_study.py) · [Exact inputs and issue clocks](../examples/parity.json)

A 1 × 2 by 2 × 6 integer product sends nine packets through a one-entry FIFO. The link can move three bytes per clock. **Sideband** carries a parity bit alongside each byte. **Packed** appends one parity byte per packet. Both protect the same active lanes. With nine beats versus twelve, why would packed ever finish first?

![Clock counts for two delays across nine window positions. With a delay of 59 and window start 20, sideband takes 86 clocks and packed takes 31.](../examples/parity.svg)

The memory model assigns latency by **issue clock**. For a window starting at s, reads issued at s and s+1 have their source available at s+delay. The first window starts at 9. Move the second window while keeping the two resets at 0 and 1, READY pattern 1011 and all operand values fixed.

| Delay setting | Second start | Sideband clocks | Packed clocks |
| ---: | ---: | ---: | ---: |
| 2 | 20 | 28 | 31 |
| 59 | 20 | 86 | 31 |
| 59 | 18 | 28 | 91 |

At start 20, sideband issues its seventh read at **20**. The only queue entry stays occupied until **79**. Packed issues that read at **23**, outside the window. Move the window two clocks earlier and the packed read at **18** encounters the delay instead. The result matrix stays identical. This inversion depends on when the model samples latency. It is a poor basis for choosing a faster link in general.

## Cost at fixed work

Multiply two synthetic 5 × 5 matrices on the 2 × 2 mesh with automatic row rotation, overlapping registered grants, two queue entries and delay setting 9. Each run transmits 53 requests with 150 active data bytes. Packed transmits 203 bytes after rounding the parity bits separately for each request. No beat is shared across packets.

| Data bytes per beat | Extra sideband wires | Beats, sideband → packed | Publication clocks, sideband → packed |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 150 → 203 | 234 → 285 |
| 2 | 2 | 85 → 118 | 186 → 206 |
| 3 | 3 | 69 → 85 | 179 → 186 |
| 4 | 4 | 53 → 69 | 167 → 179 |

For width four, 16 extra beats add 12 clocks. Computation, stalls and link activity can overlap. The [data file](../examples/parity.json) also covers depths one and four. Both schemes store up to four check bits per request plus four bits for each of two saved copies. At depth two this is **16 logical bits**. Sideband adds one signal per byte of serializer width. Packed adds no serializer wires. The downstream receiver sees a complete packet and its parity in either case. Copies bypass the serializer. The model charges no extra cycle for parity logic.

Across the [5,580-case panel](../examples/parity_panel.py), sideband matches the unprotected port and event traces byte for byte. The independent Python calendar and source replay checked 1,502,882 completed sideband clocks and 1,692,682 completed packed clocks. Of 5,271 cases completed by both, packed took longer in 4,243, tied in 899 and finished earlier in 129. The remaining 309 lack a scheduling guarantee for at least one mode (25 sideband only completed, 37 packed only, 247 neither). They contribute no paired speed comparisons. The panel includes interrupted work, so its modes can issue different numbers of requests.

## Detection boundary

The sender records even parity at enqueue. On every valid presentation, including stalls, the receiver checks each active signed byte before accepting or discarding it. A copy inherits the original check bits. The [raw tap](INGRESS.md) records the failing offer, then the probe stops with exit 2 and reports the clock and lane. A failure during drain can occur **after** the modeled publication clock. There is no rollback or retry.

The [six synthetic cases](../examples/source_study.py) cover both memory and saved copies. The test compiles an instrumented sender in a temporary directory. Each trial flips one stored bit. It compares the decoded prefix and terminal raw sample to a clean capture and requires rejection on the first affected offer.

| Fault | Sideband detections | Packed detections |
| --- | ---: | ---: |
| Single data bit | 1,480 / 1,480 | 1,480 / 1,480 |
| Active parity bit | 185 / 185 | 185 / 185 |
| Two bits in one selected byte | 0 / 28 | 0 / 28 |
| One bit in each of two lanes | 1 / 1 | 1 / 1 |

Within the single-bit trials, 252 target copies, 36 first appear after publication, and 450 sideband or 567 packed first appear while stalled. These subsets overlap.

Two additional experiments use A = [3, 4] and B = [2, 2] transposed. Changing 3 to 2 **before** encoding produces 12 instead of 14. Substituting the entire encoded word for the adjacent value 4 produces 16. Both pass parity. The [offline source checker](SOURCE_BYTES.md) finds both errors and all 28 same-byte pairs. The substitution models the effect of a wrong-address read by replacing the byte and its check bit together. The model does not simulate an address decoder.

## Reproduce locally

Use Python 3.10+, a C++17 compiler and Make from the project directory.

```sh
make parity
python3 -B -m unittest discover -s tests -p test_parity.py
python3 -B examples/parity_panel.py
```

To inspect the 86 versus 31 clock case, capture both runs. Each log ends with the publication clock followed by the row-major product.

```sh
echo '2 59 1011 0 1 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift 0 fifo 1 3 shape 1 2 6 3' > build/phase.txt
build/watch --sideband --ingress < build/phase.txt > build/side.events 2> build/side.csv
build/watch --packed --ingress < build/phase.txt > build/packed.events 2> build/packed.csv
tail -n 1 build/side.events
tail -n 1 build/packed.events
```

The flags require a bounded two-copy link and are mutually exclusive. For packed traces pass `--packed` to `python3 -m verify.source_bytes` with a witness containing the matching stimulus. The CSV contains data and controls only. Serializer occupancy is modeled in bytes, with no bit-level waveform. IDs, lane masks and inactive padding are outside the parity check. Counts describe synthetic model runs. Physical area, clock frequency, RTL equivalence and real fault rates remain unmeasured.
