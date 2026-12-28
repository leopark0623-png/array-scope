# Can one address check per transfer cover every byte?

[Open the replay](../tile-origin.html#laneRotation) · [Address observer](ADDRESS_WATCH.md) · [Back to ArrayScope](../README.md)

An 8-byte write port accepts a transfer only when ready is high. A checker that samples lane `clock % 8` covers all 16 tile bytes in the always-ready example. Change only write readiness to `0001` and it catches just four. Accepted clocks are now 7, 11, 19, 23, … so the checker sees only lanes 7 and 3.

![First detection by accepted transfer number for each tile-local byte](../examples/lane_rotation.svg)

## Reproduce it

Run these commands from the project directory with a C++17 compiler, Python 3 and Make. The full capture checks also use Node.js.

```sh
make build/arrayscope
echo '8 1 8 1 2 -1 1 3 -4 1 2 4 5 6 7 8 9 10 11' | build/arrayscope \
  --resume 1 --size 2 --order snake --bandwidth 8 --stalls 1 \
  --write-ready 0001 --watch-address 6
python3 -B examples/lane_rotation.py
python3 -B -m unittest discover -s tests -p test_lane_rotation.py
make port-capture-check
```

The clean synthetic outer product uses signed INT8 operands and sixteen 2×2 tiles of INT32 results. Expect 192 clocks, 256 byte writes, 32 comparisons and zero mismatches. Extract the project ZIP and open `tile-origin.html` locally with its examples directory. Select **8 B · 1 in 4** and byte 6. Transfer 13 catches it with per-span rotation. The clock policy never checks that byte in this run.

The [generator](../examples/lane_rotation.py) builds a temporary C++ variant that flips address bit zero at one selected tile-local byte offset every time that byte is written. Each column has its own run and the same fault recurs across tiles and retries. This can overwrite a neighbor. It differs from exchanging a pair of whole words. Runs continue after detection to keep the comparison budget equal.

## What advances the selector?

Let L be the number of valid bytes in this accepted output transfer. All four policies compare one actual destination with its expected address, even for a short final transfer. Modes 1 and 3 remain available for denser checks.

| Flag value | Lane within the transfer | What can go wrong |
|---|---|---|
| 2 | Zero | Other lanes never get checked. |
| 4 | Zero-based model clock modulo L | A periodic ready mask can restrict the set of lanes. |
| 5 | Prior accepted output transfers modulo L | Repeated tile shapes can lock the counter to a subset of lanes. |
| 6 | Prior visits to this (tile-local start offset, L) modulo L | Rare spans can end before all lanes have been checked. |

With B transfers per identical tile, the global counter returns to the same span in steps of B. Its period is the smallest positive k for which kB is divisible by L, or **L / gcd(L, B)**. With B = 2 and L = 8, the first half sees only even lanes and the second only odd lanes.

Per-span rotation takes unit steps. Any L consecutive accepted visits to the same span cover every lane once. This guarantees detection within L visits if the same lane is faulty on every visit. The two alternating 8-byte spans therefore need at most 16 accepted transfers. Sixteen is optimal here because each comparison can cover only one of the 16 offsets. An abort can disturb alternation. No finite clock bound follows without a progress assumption.

## Results from 320 separate injections

Each policy column counts detected offsets out of 16. The last column gives the latest first detection for mode 6, using one-based transfer numbers and zero-based clocks. Total clocks include the rest of the job.

| Port | Write ready | Abort clock | Transfers | Clocks | Fixed | Clock | Global | Per span | Last hit (transfer / clock) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 8 B | 1 | none | 32 | 113 | 2 | 16 | 8 | 16 | 16 / 56 |
| 8 B | 0001 | none | 32 | 192 | 2 | 4 | 8 | 16 | 16 / 95 |
| 8 B | 00000001 | none | 32 | 256 | 2 | 2 | 8 | 16 | 16 / 127 |
| 8 B | 0001 | 11 | 33 | 204 | 2 | 4 | 9 | 16 | 17 / 107 |
| 5 B | 001 | none | 64 | 243 | 4 | 4 | 16 | 16 | 19 / 74 |

The monitor outlives a job reset. A held or cancelled transfer never advances the visit count. At clock 11 the second transfer is cancelled, leaving the second span one visit behind. A separate test aborts eight jobs after two accepted transfers each. Keeping phases catches all 16 faults before the final job starts. Clearing both phases on every abort would check only offsets 0 and 8 during those retries.

For modes 4–6, `address_watch.accepted_beats` counts accepted output transfers across all attempts. `first_beat` and `final_job_first_beat` both use that global numbering, with zero for no hit. The latter only considers faults in the last job. See `first` and `final_job_first` for the clock and addresses.

[Compare one shared phase with per-span rotation](SHARED_PHASE.md) on clipped tiles and aborted writes.

## Cost and limits

Mode 6 reports `local_counters` and `local_phase_bits`. Two 8-byte spans require two three-bit phases. The 5, 5, 5, 1 split needs nine phase bits because a single-byte tail needs no state. The estimate sums ceil(log₂ L) per distinct span. It excludes keys, selection logic, expected-address generation, counters for reporting and reset retention. The software uses a map that grows with the set of encountered spans. Neither hardware area nor clock frequency was measured.

The [Python tests](../tests/test_lane_rotation.py) derive transfer times from an independent calendar for the table, group visits offline and reconstruct expected destinations from matrix coordinates. They also vary edge shapes, traversal, port widths and replacement times. The eight-abort stress case takes its transfer times from a clean C++ trace and checks selection and witnesses independently. These are software experiments. Sampling can miss transient errors, faults tied to one specific tile, and changes after the write boundary.
