# When a wider port costs 18 clocks

[ArrayScope](../README.md) · [Transfer timeline](../tile-origin.html#port) · [Fixed-frame experiment](TILE_ORIGIN.md)

An 8-byte staging buffer can accept one 8-byte prefetch beat. Change the bus to 9 bytes and a full beat no longer fits. The model waits for a demand load instead of splitting a beat to fill spare room. This costs 20 load clocks on the synthetic job below. Stores save two clocks, so the run takes 18 more. Adding one byte to the stage recovers all 18.

![Tile 1 starts at clock 43 with an 8-byte port, 45 with a 9-byte port, and 43 with a 9-byte port and stage.](../examples/port_capture.svg)

## Reproduce

Use C++17, Make, Python 3.10+ and Node.js 18+ from the project directory. The page runs locally after extracting the ZIP with its examples folder intact.

```sh
make port-capture-check
python3 -B examples/port_capture.py --case 5 --save build/restart.bin
python3 -B examples/port_capture.py --case 5 --replay build/restart.bin
```

The save command creates a new file and refuses to overwrite an existing one. Case 5 should yield 168 timed samples in 234 bytes. To audit the full bus log for case 0, including denied offers, run the production executable directly.

```sh
python3 -c 'print(14,4,11,*range(-55,56,2),*range(43,-44,-2))' | \
  build/arrayscope --resume 1 --size 4 --bandwidth 8 --stage 8 --stalls 1 \
  --read-ready 101 --write-ready 001 --trace 1 --inspect 1 > build/port.json
python3 -B examples/port_capture.py --case 0 --audit build/port.json
```

## What moves and what waits

The input is the same 14 × 4 by 4 × 11 signed INT8 job used for tile identification. This run uses the actual C++ stream scheduler with two cache slots and one shared port. Twelve row-major tiles include partial rows and columns. Each tile holds before steps 2 and 7 when reached. Read and write masks repeat from absolute clock zero, including across reset. The trace's ready field indicates an accepted offer. The stage holds input bytes for the next tile. Each C element takes four little-endian bytes.

| Case | Port / stage (B) | Read / write | Load | Advance | Hold | Drain | Store | Reset | Total | Prefetched B | Record B |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 8 / 8 | 101 / 001 | 25 | 110 | 23 | 0 | 223 | 0 | 381 | 88 | 184 |
| 1 | 9 / 8 | 101 / 001 | 45 | 110 | 23 | 0 | 221 | 0 | 399 | 8 | 184 |
| 2 | 9 / 9 | 101 / 001 | 25 | 110 | 23 | 0 | 223 | 0 | 381 | 98 | 184 |
| 3 | 8 / 8 | 101 / 1 | 24 | 110 | 23 | 0 | 77 | 0 | 234 | 88 | 184 |
| 4 | 8 / 32 | 10000 / 1000 | 21 | 110 | 23 | 7 | 296 | 0 | 457 | 184 | 184 |
| 5 | 8 / 32 | 10000 / 1000 | 40 | 139 | 29 | 9 | 355 | 1 | 573 | 228 | 234 |

Every uninterrupted job reads 232 bytes and writes 616. Prefetched bytes are included in reads. The short A panel at row 12 still fits in case 1. At clock 43 in case 0, tile 1 advances while the port waits to fetch tile 2. The same request succeeds at 44 and fill changes from 0 to 8. In case 1 those two clocks finish tile 1's own load. A blocked port need not stop the mesh. Adding blocked clocks to the phase totals would double-count overlap.

Case 4 holds a read through the last advance of tile 2. Drain spans 112–115, including acceptance. Case 5 resets at 113, cancelling the offer and restarting from tile 0 at 114. Including discarded work, it reads 308 bytes and writes 744. These are simulated service times and logical payload sizes. They exclude physical bus padding, clock frequency, area and the cost of any hardware recorder.

## Two levels of evidence

The [Python reference](../verify/port_capture.py) slices the operand panels and independent dot products into fixed beat queues. It predicts each transfer from absolute readiness, remaining capacity and the known two-slot reuse pattern. It compares the offset, data, target, acceptance and fill on every clock. Geometric dot-product prefixes predict all 16 cells on every advance and hold, including inactive lanes. Reset clears queued work and shape ranks. Only the start of a mesh burst consumes a rank. A tile interrupted before its first step contributes no mesh samples.

The compact record contains a two-byte little-endian gap, one protected shape rank byte, a one-byte sample count and one XOR signature per mesh clock. Gaps count elapsed clocks outside the mesh. Reset and end use a gap and a single marker (FE or FF). A reset takes a clock and the end marker takes none. The encoder packs observations after the run. Replay uses the known case to validate times, tags, lengths and bytes, including any partial burst. The 133 samples plus 12 four-byte headers and a three-byte trailer take 184 bytes. Configuration and port data stay outside this count. Cases 0 and 2 produce identical records despite different transfers. Even changes to an accumulator can also leave its low bit unchanged.

[Automated tests](../tests/test_port_capture.py) exercise 16 port widths × 5 stage sizes × 3 mask pairs and inject reset at each of the 457 clocks in case 4. They also reject all 184 truncated prefixes of case 0, altered headers and changed signature bytes. A temporary C++ mutant toggles one bit of the first store beat after each denial. The first byte reads **04 → 05 → 04** at clocks 18–20. All accepted data, the result matrix and the compact record match the clean run. The full audit rejects clock 19.

The decoder assumes this job, known masks and at most one reset. It checks a recording against a reference and cannot locate arbitrary faults from a signature alone. The existing fixed-frame diagnosis rates do not transfer to these variable-length records. RTL comparison remains open.
