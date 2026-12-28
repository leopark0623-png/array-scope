# How little state can track a write address?

[Open the replay](../tile-origin.html#sharedPhase) · [Per-span baseline](LANE_ROTATION.md) · [ArrayScope](../README.md)

With a 9 × 17 output and an 8-byte write port, both selectors catch every one of 64 persistent address faults by transfer 68. One uses 26 logical phase bits and the other uses three. The smaller selector depends on finishing tiles. Cancel eight jobs halfway through their first tile and the difference becomes visible.

![Logical phase bits and the first transfer to detect each fault under repeated cancellation](../examples/shared_phase.svg)

## Run the comparison

From a project checkout with C++17, Make, Python 3 and Node.js, run the following commands. To inspect the transfers offline, extract the ZIP, open `tile-origin.html` and select **Repeated aborts** in section 08. Move the slider to transfer eight.

```sh
make build/arrayscope build/shared-phase
echo '9 1 17 -3 -2 -1 0 1 2 3 -3 -2 -5 -4 -3 -2 -1 0 1 2 3 4 5 -5 -4 -3 -2 -1 0' | \
  build/arrayscope --resume 1 --size 4 --bandwidth 8 --stalls 1 \
  --order snake --write-ready 0001 --watch-address 7
./build/shared-phase
python3 -B examples/shared_phase.py
python3 -B -m unittest discover -s tests -p test_shared_phase.py
make port-capture-check
```

The clean INT8 outer product takes 396 model clocks. The monitor checks 77 of 612 byte destinations, finds zero errors and reports eight completed largest tiles. Use mode 6 for the per-span reference. The [generator](../examples/shared_phase.py) compiles a temporary sink variant and checks the saved data against 416 separate runs. Each run flips the low address bit for one tile-local byte offset every time that offset is written. Only accepted transfers count, including those in jobs later discarded.

## Why the shared counter works

The output stream serializes each INT32 tile in row order and restarts byte numbering at zero for every tile. For output M × N, mesh edge d and port width W, the largest tile occupies **S = 4 min(M,d) min(N,d)** bytes. Its longest transfer contains **P = min(S,W)** bytes.

1. Start with phase zero. For a transfer with L valid bytes, check lane `(phase % P) % L`. The expected address comes from the independent [matrix cursor](../src/address_watch.hpp).
2. When an accepted transfer ends at tile-local byte S−1, advance the phase modulo P. A shorter tile cannot reach that byte. Held offers and interrupted prefixes leave the counter unchanged.
3. Keep the phase across retries. A new job may shrink P. Project the saved value into the new period when sampling and clear the job's completion count.

Each completed largest tile visits every span in the same byte order. Over P such tiles the phase takes every value from 0 to P−1. Each span has length L ≤ P, so each lane is selected at least once, including lanes in the short tail. Any number of smaller tiles can intervene. This establishes coverage of every tile-local offset for a persistent error that also occurs on largest tiles.

The JSON fields `final_job_largest_tiles` and `final_job_period` give the completed count and P. When the count reaches P, `final_job_all_offsets_sampled_by_bound` becomes true. False means the sufficient condition has yet to be met. It cannot identify which bytes were missed. There is no elapsed-clock guarantee without forward progress. Errors restricted to one tile, transient corruption and changes after writing fall outside this guarantee.

## Measurements from synthetic writes

All cases repeat ready mask `0001`. Each policy checks one address per accepted transfer. The table lists logical phase bits and distinct injected offsets detected across separate runs.

| Output | Mesh | Port | Transfers | Clocks | Per-span bits | Shared bits | Per-span hits | Shared hits |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 9 × 17 | 4 × 4 | 8 B | 77 | 396 | 26 | 3 | 64/64 | 64/64 |
| 8 × 17 | 4 × 4 | 7 B | 86 | 416 | 28 | 3 | 64/64 | 64/64 |
| 5 × 29 | 4 × 4 | 8 B | 73 | 380 | 26 | 3 | 58/64 | 58/64 |
| 2 × 2, eight aborts | 2 × 2 | 8 B | 10 | 145 | 6 | 3 | 9/16 | 2/16 |

On the 5 × 29 job only seven largest tiles finish. The smaller tiles supply the final lane for the first two spans. Both policies miss offsets 23, 31, 39, 47, 55 and 63.

For the tagged retry case, the first half of the tile is accepted at clock 11. At clock 15 reset cancels the second half. This repeats every 16 clocks for eight attempts. The last job accepts both halves at clocks 139 and 143. The shared counter keeps selecting byte zero and finally checks byte eight. The per-span counter covers bytes zero through seven during the interrupted attempts and also catches byte eight. Prefer separate counters when interrupted prefixes are important.

## What the bit counts include

For the 9 × 17 example, eight 8-byte spans and one distinct 4-byte span need 8 × 3 + 2 = 26 phase bits in mode 6. A generic keyed table could also spend three bits for the span index, three for length minus one and one valid bit per entry, adding 63 bits for nine entries. A fixed layout can omit those tags. The software uses a map.

Mode 7 uses no span entries. Its `shared_phase_bits` is ceil(log₂(min(W,4d²))) for the configured mesh, allowing later job dimensions to change. The largest supported mesh needs at most ten phase bits. The C++ implementation stores the phase in a 16-bit integer. Both policies use the stream cursor and witness registers. The shared policy also needs end detection, lane selection and a completion count for reporting. On x86-64 with GCC 14.2 the common observer object occupies 192 bytes before dynamic map entries. These are model and software costs. Hardware area, timing and power remain unmeasured.

## Verification

The [Python tests](../tests/test_shared_phase.py) derive phases by ranking preceding largest tiles, check an independent calendar for the first three rows and use explicit expected clocks for the tagged retries. They cover a custom path, port widths up to 65,536 bytes and replacements at every clock of a job with an 11-byte period.

The [C++ test](../tests/shared_phase.cpp) feeds complementary address patterns to two observers. Only the predicted address is correct in one copy and only that address is wrong in the other. It checks 556 mesh and port combinations with 322,385 accepted transfers per copy, including one-byte transfers and periods up to 1,024. This isolates the sampler from the full simulator.
