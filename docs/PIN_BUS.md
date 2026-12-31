# A reset halfway through a 32-bit write

[ArrayScope](../README.md) · [Stimulus](../examples/pin_bus.py) · [Independent checks](../tests/test_pin_bus.py) · [Single port](STREAM_PINS.md)

The bus accepts 38 bytes for a 36-byte matrix. Where did the other two bytes go?

Run `make pin-bus-check` with Make, C++17 and Python 3.9+. For a shorter report after building, run `python3 -B examples/pin_bus.py`. To inspect raw JSON, add `--pin-bus parallel` to the [single-port command](STREAM_PINS.md#replay-the-experiment) and change the reset clock to 51. Use `--pin-bus priority` for the competing data path.

## Follow one output word

The signed 3×5 by 5×3 example uses two-byte beats and a 16-byte stage. C starts with the little-endian word 04 00 00 00. Tile 1 needs one more byte from panel B. The table shows the parallel run.

| Clock | B read | C write | Buffered C bytes | Visible generation |
|---|---|---|---:|---:|
| 49 | Hold offset 4 | Accept 04 00 | 2 | −1 |
| 50 | Hold offset 4 | Hold 00 00 | 2 | −1 |
| 51 | Cancel | Cancel | 0 | −1 |
| 52 | New job loads A | Idle | 0 | −1 |
| 178 | Idle | Last acceptance | 36 | −1 |
| End of clock 178 | | Publish | 0 | 1 |

Reset has priority over both handshakes, even when the read mask permits a transfer at 51. The first two bytes count as traffic. Aborting the provisional bank discards them. Generation 1 restarts from empty state and writes all 36 bytes. The working mesh and stage clear on clock 51.

The trace records `pending` and `visible` after each transfer or reset and before publication. An unpublished bank has visible generation −1. The final `sink` object reports discarded bytes, published bytes, visible generation, remaining pending bytes and the clock boundary at commit. Boundary 179 follows clock 178 without an extra bus cycle.

## Compare two data paths

Both modes offer reads during stores. Parallel can accept one beat per direction on the same clock. Priority shares one data path and grants a ready store first. A stalled store leaves the path available. Each row uses the same periodic masks and no reset.

| Bytes per beat | Parallel clocks | Priority clocks | Parallel simultaneous grants | Split-word cuts, parallel / priority |
|---:|---:|---:|---:|---:|
| 1 | 233 | 239 | 3 | 14 / 18 |
| 2 | 125 | 125 | 1 | 2 / 4 |
| 3 | 98 | 104 | 1 | 2 / 2 |

A cut follows a clock with two held offers and an incomplete output word. At width two, accepting both beats once saves no time in the uninterrupted example. With reset at 51 the masks keep running through restart and the two jobs finish in 179 and 182 clocks respectively. Extra bandwidth helps only when the schedule can use it.

The tests sweep clock zero through the completion boundary inclusive for each row and mode. These 930 runs include 42 split-word cuts. Python schedules output service first and overlays input reservations at absolute times. It reconstructs partial sums from matrix coordinates and checks both offers, the sink and the pins. Corrupting a recorded input, pending count, visible generation or restart generation must identify the first bad clock.

The [replacement experiment](BYTE_REPLAY.md) adds changed operands and explicit commit. This synthetic C++ experiment uses one optional reset with the same operands. It cannot establish provenance for identical byte values from different jobs. The normal retry interface is unchanged. Physical port cost, external RTL timing and hardware throughput remain unverified.
