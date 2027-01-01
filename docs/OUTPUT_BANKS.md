# Two banks, one read each

Which two accumulators can the output packer read together? On a 2 × 2 mesh, alternating banks by physical PE number works well for a full tile. A one-column tail instead needs PE 0 and PE 2, both on bank 0. **Stripe** changes the assignment at retirement to alternate banks in the order the packer will actually visit the words.

[Download the ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [output-banks.html](../output-banks.html) locally. Leave all seven ready bits on. Switch from one column to two, then select **Keep until used**. Each card shows the clock of each physical read and the wait before acceptance.

## A reversal on a five-byte bus

The [synthetic example](../examples/output_banks.py) multiplies a column containing 2 and −3 by a row containing 1, then by a row containing 1 and 2. The bus, mesh, stalls and handshake rules stay fixed. Times include reset at clock 0, replacement with the same operands and the final commit. Compare layouts within a row.

| Output | Split word | Write ready | Two ports | Linear | XOR | Stripe |
|---|---|---|---:|---:|---:|---:|
| 2 × 1 | Reread | Always | 9 | 10 | 9 | 9 |
| 2 × 2 | Reread | Always | 13 | 13 | 14 | 13 |
| 2 × 2 | Reuse | Always | 13 | 13 | 13 | 13 |
| 3 × 3, eight-byte bus | Reuse | 101 | 31 | 34 | 31 | 31 |
| 3 × 3, eight-byte bus | Reuse | 0000111 | 34 | 34 | 34 | 34 |

- With one column, the first five bytes need PE 0 and PE 2. XOR puts the two on different banks.
- With two columns, the transfer starting at byte 5 needs the last three bytes of PE 1 and the first two of PE 2. XOR puts both in bank 1. It reads address 0 at clock 9 and address 1 at clock 10. Linear reads both at clock 9. Keeping PE 1 across acceptance removes the second request for it.
- The last two rows use the existing [three-by-three workload](../examples/packed_bytes.py). The same extra collection edge costs three clocks under one ready mask and zero under another. READY repeats in absolute time, so a delayed offer can miss a window or land inside an existing wait. The three-bit example is separate from the seven-bit sweep.

With all 127 nonempty seven-bit masks, rereading gives XOR 64 wins on the one-column job and Linear 63 wins on the two-column job. The other patterns tie in each case. Reuse makes all 127 two-column cases tie. On the larger example XOR wins 20 and ties 107 under each policy. These counts describe specific workloads and phases.

## Storage and arbitration

Use the [two-port](TWO_PORTS.md) capture with `--pack-ports reread` or `--pack-ports reuse`. Add `--pack-banks linear`, `--pack-banks xor` or `--pack-banks stripe` to the stream-pins executable. Omitting the bank option preserves unrestricted pairing. Banked runs store actual tagged 32-bit results in two vectors instead of the full output scratch matrix. The destination sink remains separate.

For mesh side D, live tile width W and local row and column r and c, physical cell z = rD + c and outgoing word q = rW + c. Each cell uses address floor(z/2) in its assigned bank.

| Layout | Bank number | Row rule |
|---|---|---|
| Linear | z mod 2 | Flip every other row when D is odd |
| XOR | (r XOR c) mod 2 | Always flip every other row |
| Stripe | q mod 2 | Flip every other row when W is odd |

**Why Stripe fits.** The only possible address aliases are aligned pairs of consecutive physical cells. Within a row, paired live cells have opposite column parity. Across rows, both cells can be live only when W = D, so their outgoing indices are consecutive. The last unpaired physical cell of an odd mesh is either unused or assigned to bank 0. The two banks therefore need ceil(D²/2) and floor(D²/2) words, including holes. A 2 × 2 mesh holds 16 payload bytes in total. Stripe may change a cell's bank between tiles. The model assumes selectable routing at capture and charges no extra clock for it.

The [collector](../src/stream_pins.hpp) issues up to two consecutive fresh words per edge. It defers a conflicting second word to the next edge, without skipping ahead. Stripe maps consecutive fresh words to opposite banks. A carried prefix changes the first requested word but preserves contiguity. A held transfer never rereads the banks. Reset cancels the current window before any read and the next retirement initializes fresh slots.

## Reproduce and challenge the result

From the project directory with a C++17 compiler, Make, Python 3 and Node.js, run

```sh
make output-banks-check
python3 -B examples/output_banks.py
```

- The [calendar](../tests/test_stream.py) minimizes the number of contiguous legal groups by dynamic programming. A valid group is a singleton or two adjacent words on different banks. The [reference](../tests/pin_reference.py) separately verifies exact issue order, including the prefix before a reset. The new `bank_reads` rows record [clock, outgoing word, bank, address, actual PE]. The [collection trace](TWO_PORTS.md) identifies the tile and generation.
- The [placement tests](../tests/test_output_banks.py) cover all 136 combinations of D from 1 to 16 and W from 1 to D at maximum height, plus resets, backpressure, partial tiles and invalid options. The [fault test](../tests/output_bank_fault.py) flips the address bit in a temporary C++ build. With all sums zero, the output matrix and bus bytes stay correct. Both read identity and downstream byte routing detect all six injected cases at clock 8.
- The [sweep](../tests/bank_sweep.py) checks 3 shapes × 2 split policies × 127 masks × 4 configurations = 3,048 runs with parallel channels. All 762 Stripe traces match the two-port reference after removing the extra bank log. Run `python3 -B tests/bank_sweep.py --write` to regenerate the embedded data. The [viewer test](../tests/output_banks.cjs) drives the controls in Node with a simulated DOM.

This is a cycle model of a parallel snapshot followed by single-read register banks. It assumes same-edge reads. It excludes write serialization, routing delay, area, power and clock frequency. The pairing argument depends on contiguous row-major output and a single tile in flight. RTL equivalence and hardware measurements remain open.

[Back to ArrayScope](../README.md)
