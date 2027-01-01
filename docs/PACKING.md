# Which accumulator supplied each byte?

A correct output address and a fresh [offer](OFFER_SOURCES.md) can still carry bytes selected from the wrong accumulator. The replacement probe now follows each signed 32-bit word from the physical processing element (PE) into a transfer. This also reveals how alignment affects the number of source words the packer must select.

[Open the inspector locally](../packing.html) after downloading the project. Start at **7-byte split**. The selected byte is the sign byte of −3. Choose **Compare 8 bytes**. The same byte moves from slot 0 of the second transfer to slot 7 of the first. Its destination stays at byte address 7. Change the ready phase to move the acceptance edges.

![Comparison of the second transfer and total cycles for two bus widths](../examples/packing.svg)

## Reproduce

Use Make, a C++17 compiler, Python 3 and Node.js. From the project directory run

```sh
make packing-check
python3 -B examples/packed_bytes.py
```

The target checks cancellation, malformed traces and physical order, regenerates the 80 cases in memory, verifies the embedded JSON and SVG, exercises all 2,880 byte positions with a Node DOM stub and builds a temporary fault injector. The Node checks cover data and interaction logic. They do not test browser rendering. To regenerate the data in [packing.html](../packing.html), run `python3 -B tests/packing_data.py --json` and replace the contents of the script element with ID `runs`. Run `python3 -B examples/packing_chart.py > examples/packing.svg` after updating the data.

## Synthetic workload

[The example](../examples/packed_bytes.py) multiplies two 3 × 3 matrices using a 2 × 2 mesh. The left matrix has first column [1, 2, 3] and all remaining entries zero. The right matrix has first row [5, −3, 9]. The last term is zero in every dot product. It still takes a valid token to finish the computation. Reset at clock 0 cancels the initial job. An identical replacement starts at clock 1.

The array visits tiles in snake order. Rows below list physical PE indices, numbered from zero in row-major order.

| Tile | Output origin | Live PEs in serialization order | Bytes |
|---:|---|---|---:|
| 0 | (0, 0) | 0, 1, 2, 3 | 16 |
| 1 | (0, 2) | 0, 2 | 8 |
| 2 | (2, 2) | 0 | 4 |
| 3 | (2, 0) | 0, 1 | 8 |

The model uses parallel input and output channels, a 16-byte stage, a two-entry cache, read mask 101, commit mask 001 and one ready write every five clocks. Phase p means the write channel is ready when the absolute clock modulo five equals p. Each tile starts a fresh transfer. The last transfer may be short.

## Width versus selection demand

A transfer covering tile bytes a through b inclusive touches floor(b/4) − floor(a/4) + 1 source words. The peak is the largest such count across all transfers. Total selections count a split word once for each transfer it touches. Holding a transfer under backpressure adds waiting clocks without reading the same sources again.

| Bytes per transfer | Transfers | Peak words | Total selections | Cycles at phases 0, 1, 2, 3, 4 |
|---:|---:|---:|---:|---|
| 4 | 9 | 1 | 9 | 69, 69, 69, 66, 66 |
| 6 | 8 | 2 | 12 | 57, 60, 60, 60, 63 |
| 7 | 8 | 3 | 13 | 57, 60, 60, 60, 63 |
| 8 | 5 | 2 | 9 | 42, 45, 45, 45, 48 |
| 9 | 5 | 3 | 10 | 42, 45, 45, 45, 48 |
| 16 | 4 | 4 | 9 | 39, 39, 39, 42, 42 |

At phase 4, bytes 7–13 of tile 0 span three words. The transfer starts at clock 15, waits four clocks and fires at 19. With eight bytes per transfer, bytes 8–15 fit exactly into two words. The whole job takes 48 instead of 63 clocks, a 23.8% reduction. All five phases save 15 clocks. Moving from eight to nine bytes gives no further cycle savings here and increases peak demand. Six and seven bytes also tie on cycles despite different peak demand.

Width affects reads and writes together. The simulation allows every requested source word to be selected in one clock. Counts describe the demand on a packer without cross-transfer reuse. They cannot establish physical port count, critical path, device area or energy. A two-port implementation might stage extra reads or retain split words. That choice could change the stall pattern.

## Trace and independent checks

The [mesh](../src/model.hpp) passes the selected register by reference during retirement. [The probe](../src/stream_pins.hpp) keeps its index, tile, generation and last valid token clock alongside the value. A stall does not advance that clock. A zero operand can disable addition while its valid token still advances. [The serializer](../src/stream.hpp) uses the selected word and lane for both extraction and tracing.

The replacement pin JSON adds `routes`. Each entry contains `[pack_clock, tile_byte_offset, source_generation, source_tile, physical_PE, last_token_clock, source_lane]`. A blocked beat has one packing event and potentially several offers. Reset drops the pending beat but retains its historical packing records. The separate offer and sink checks cover subsequent selection and acceptance.

[The Python reference](../tests/pin_reference.py) reconstructs live tile dimensions, physical stride and the clock of advance K − 1 + local row + local column from its own calendar. [The inspector check](../tests/packing_data.py) additionally enumerates explicit physical cell sequences for the four tiles. In the right tail, the second word comes from PE 2 even though it is word 1 in the packed tile.

## Selector faults

[Three temporary C++ mutations](../tests/route_fault.py) change the register passed at retirement, the tile word read by the serializer or the byte lane. The ordinary build contains no fault switch. The sweep uses widths 1, 2, 3, 4, 7, 16 and 64, two arbitration modes and zero, equal and distinct sums. It resets around packing and acceptance, including completed runs and clean retries after cancellation.

| Injected selection | Trials | Wrong route | Bus data differed | Final matrix differed |
|---|---:|---:|---:|---:|
| Neighboring PE | 552 | 510 | 170 | 28 |
| Previous tile | 552 | 300 | 100 | 28 |
| Low byte instead of lane 1 | 552 | 504 | 336 | 56 |
| Total | 1,656 | 1,314 | 606 | 112 |

The checker identified the first affected packing clock and offset in all 1,314 activated cases. The other 342 trials never packed the targeted bytes. All 552 clean references passed. Equal bytes can hide a route error, and a later reset can discard a visible bus error before publication. The counts describe these directed trials only. Correct routing does not establish correct arithmetic, so the PE and matrix checks remain necessary. The tags are software instrumentation. No HDL simulation or hardware measurement is implied.
