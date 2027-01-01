# When an earlier output delays the next tile

Can a stalled output transfer hide the next bank read? Yes, but the earlier write can preempt a critical input. In one two-tile example, the second output arrives a clock earlier and the job ends **four clocks later**.

[Download the project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [the grant replay](../pack-ahead.html). Select **Lost input**, inspect clock 55, then select **Independent control**. The input and output masks stay fixed. The control changes whether reads and writes can both win on one edge.

## The counterexample

The [synthetic workload](../examples/pack_ahead.py) multiplies a 2 × 6 matrix by a 6 × 3 matrix on a 2 × 2 mesh. The first tile has two live columns and the last tile has one. Both runs use a five-byte bus, Stripe banks, split-word reuse, one-clock responses and a 128-byte staging limit. Inputs are ready at phase 6 modulo 7. The output repeats `11001`, starting with the leftmost bit on clock 0.

| Channel policy | Collection | Second output accepted | Last input accepted | Last output accepted | Clocks through commit |
|---|---|---:|---:|---:|---:|
| Output priority | Baseline | 56 | 55 | 71 | 73 |
| Output priority | Lookahead | 55 | 62 | 75 | 77 |
| Independent | Baseline | 56 | 55 | 71 | 73 |
| Independent | Lookahead | 55 | 55 | 71 | 73 |

The first transfer is offered at 53 and accepted at 54. The baseline starts collecting the second transfer at 55. Lookahead starts at 54, so its response can feed the bus at 55. Output priority denies the last byte of the next B panel. It must wait seven clocks for the next read opportunity. Some of the wait overlaps useful work. The remaining delay and the downstream write phase determine the final cost. The independent-channel control isolates the lost grant.

## How often does it matter?

For the same matrices, the [sweep](../tests/ahead_sweep.py) shifts the single ready input bit through all seven positions and tries all 31 nonempty five-bit write masks. Each comparison uses identical inputs and masks for both policies.

| Lookahead versus baseline | Faster | Tied | Slower | Change in total clocks |
|---|---:|---:|---:|---|
| Output priority | 63 | 133 | 21 | 5 saved to 4 extra |
| Independent | 77 | 140 | 0 | 5 saved to 0 extra |

In a separate single-tile test, a 4 × 3 result uses two 24-byte transfers. Lookahead saves time in 39 of 127 nonempty seven-bit masks and ties in 88. Under `0001110` it reduces completion from 26 to 20 clocks. These counts describe finite synthetic cases. They do not predict a typical speedup.

## Storage and reset

Add `--pack-ahead 1` to the [registered pipeline](BANK_TIMING.md) with `--bank-timing pipeline`. The default waits for acceptance. Lookahead latches the current bytes, releases the [word window](../src/stream_pins.hpp) and starts preparing at most one more transfer on the following clock. The cursor advances on packing. The accepted count advances only on a handshake. Their difference must equal the number of held bytes. The final partial word can stay in the window under reuse.

For G fresh bank groups, the next offer is the later of the previous acceptance plus one clock and the previous first offer plus 1 + G clocks. This includes G = 0 for a retained word. The [calendar](../tests/test_stream.py) reserves these edges before overlaying input traffic. The [independent checker](../tests/pin_reference.py) accounts for delivered words and predicts physical reads, returns, pack clocks, held bytes and sink writes even when a reset cuts the schedule.

The [C++ controller](../src/stream.hpp) emits a `pack_state` row after each output edge in lookahead mode. The fields are [clock, generation, tile, held bytes, next byte cursor, buffered words, outstanding words, complete flag]. A complete window can wait while the previous transfer still owns the bus. A new tile starts empty. Reset discards the offer, window and pending responses before they can advance.

For a bus of B bytes, the offer holds up to B bytes. The window plus outstanding reads spans at most ceil((B + 3) / 4) words, capped by the live tile size. Up to two of those words can be in flight. These are logical occupancy bounds. They exclude metadata and do not estimate physical register area.

In the 24-byte example, clock 16 ends with 24 held bytes, four buffered words and two outstanding. Reset at 17 cancels the whole operation before the first acceptance. The baseline has issued six reads and lookahead twelve. Four extra words have returned and two are cancelled in flight. Both sink discard counters show zero because no output byte has been accepted. Counting discarded sink bytes alone hides the speculative cost.

## Reproduce

With a C++17 compiler, Make, Python 3 and Node.js, run from the project directory

```sh
make pack-ahead-check
python3 -B examples/pack_ahead.py
```

- The [tests](../tests/test_pack_ahead.py) cover every reset edge of four jobs, input stalls, retained words, the maximum 256-word tile, randomized replacement jobs, invalid options and corrupted state rows.
- The [fault test](../tests/held_fault.py) changes a held byte only while the receiver is blocked. Across 127 masks it activates 15 times. The checker catches every change at the first affected clock. All accepted stores and final matrices still match.
- The sweep checks 1,122 C++ runs. Use `python3 -B tests/ahead_sweep.py --write` to rebuild the embedded grant data. The [Node test](../tests/pack_ahead.cjs) checks all 434 selections and both schedules using a simulated DOM.

This model assumes a separate latched offer, same-edge routing of bank returns to the packer and at most one subsequent transfer in the same tile. External RTL comparison, synthesis cost and hardware measurements remain open.

[Back to ArrayScope](../README.md)
