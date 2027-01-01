# Two reads per clock and one split word

A seven-byte output transfer can touch three 32-bit results. With two read ports, can keeping part of the previous transfer save a cycle? The answer depends on when the receiver is ready. In this experiment keeping the split word always removes four reads. It improves the completion time for 26 of 127 write-ready patterns.

Download the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [the replay](../port-replay.html) locally. Select **Miss a window**, then advance from clock 12 to 13. Try **Hide the delay** to see the same read constraint disappear inside an existing wait.

## Reproduce

From the project directory with Make, a C++17 compiler, Python 3 and Node.js, run

```sh
make pack-ports-check
python3 -B examples/two_ports.py
```

[The example](../examples/two_ports.py) uses the replacement pin build. Add `--pack-ports reread` or `--pack-ports reuse` to a [replacement pin capture](OFFER_SOURCES.md). Both require `--replace 1` with `--pin-bus parallel` or `--pin-bus priority`. Omit the option for the original unconstrained [packing model](PACKING.md). The extra JSON field appears only when the option is set.

## What changed in the datapath

The [word window](../src/stream_pins.hpp) reads up to two tile-local output words each clock. It builds one transfer at a time. The final reads can feed the output on that same edge. Earlier edges have phase `gather` and no valid output. Concurrent input prefetch can still make progress. Under write priority a write occupies the shared path only when accepted. Once valid, the output remains stable through stalls and neither read port issues again until acceptance.

- **Reread** clears the window on acceptance. If a word straddles the transfer boundary, the packer reads it again.
- **Reuse** keeps just the last word on an unaligned boundary. An entire short transfer may come from that word without a read. Aligned boundaries, tile changes and reset release the retained data.

The two policies use the same working window. Its logical occupancy is bounded by the smaller of the live tile word count and ceil((bus bytes + 3) / 4). With seven bytes per transfer this is at most three words, or 12 payload bytes. Reuse requires keeping one of those words valid across acceptance. These counts exclude offer registers, control and simulation tags. They do not estimate register area or timing.

The [stream](../src/stream.hpp) emits one `collections` row per collection edge, including a final edge with zero reads if all required bytes were retained. The fields are `[clock, generation, tile, tile_byte_offset, words_already_buffered, read_0, read_1]`. A read is a tile-local word index or −1 for an idle port. The buffered count includes any earlier reads for the current transfer. A reset can end a collection before an offer. Past reads remain in the trace. The next generation starts with an empty window.

## A missed acceptance window

The [3 × 3 synthetic result](../examples/packed_bytes.py) runs on a 2 × 2 mesh. The bus width stays at seven bytes in both directions. Reset at clock 0 launches the replacement at clock 1. The read mask is 101 and commit is always ready. The repeating write mask 0000111 starts from its leftmost bit at absolute clock 0. The receiver accepts at clocks 11, 12, 13 and then 18.

| Clock | Reread | Reuse |
|---|---|---|
| 11 | First seven bytes accepted | Same transfer, keep word 1 |
| 12 | Read words 1 and 2, no offer yet | Read words 2 and 3, accept bytes 7–13 |
| 13 | Read word 3, accept bytes 7–13 | Accept bytes 14–15 from retained word 3 |
| 14 | Read word 3 again, hold final bytes | First tile already written |
| 18 | Accept final bytes of tile 0 | Next tile in progress |

The extra collection clock shifts a transfer out of a ready window. Tile 0 finishes five clocks later and the complete job takes **42 versus 35 cycles**. The two runs execute the same arithmetic and transfer 36 output bytes in eight accepted beats.

## Sensitivity to the receiver

[The sweep](../tests/port_sweep.py) compares unconstrained, reread and reuse schedules on both arbitration policies for every nonzero seven-bit mask. These are 762 C++ executions. The two arbitration policies gave the same output timing here, so each mask counts once. Reuse matched the unconstrained trace after removing collection metadata. The two-port models made 13 reads with rereading and 9 with reuse. The unconstrained model has no port counters.

| Cycles saved by reuse | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Masks | 101 | 8 | 2 | 0 | 2 | 1 | 4 | 9 |

In 64 patterns, both designs accept the split transfer at the same clock. In 37 more, the reread model finishes the first tile later but catches up before commit. For example, with 0000011 the first tile finishes at clocks 20 and 19 respectively, yet both jobs take 43 cycles. A uniformly enumerated mask set is a sensitivity test. It gives no probability for a particular receiver in the field.

## Checks and limits

[The independent scheduler](../tests/test_stream.py) reserves collection time by counting intersected words before assigning ready slots. [The checker](../tests/pin_reference.py) enumerates byte addresses and intersects successive word sets to predict each read. It constructs the full calendar before cutting at reset, including partially collected transfers. It checks both channels, PE state, packing routes, held offers, accepted bytes and commit.

[Regression cases](../tests/test_pack_ports.py) include reset at every edge of two example widths, a 256-word tile taking 128 collection clocks, held and accepted prefetch during collection, malformed samples and invalid options. The [Node test](../tests/port_replay.cjs) checks controls and timeline contents with a DOM stub. Regenerate the embedded data with `python3 -B tests/port_sweep.py --json` and replace the contents of the script element with ID `runs`.

The model assumes independent reads of any two output words, zero additional registered latency, and no overlap between collection of a new transfer and a held one. It does not model bank conflicts, physical memory timing or energy. The comparison is a C++ simulation with synthetic inputs. It has no RTL or device measurements.
