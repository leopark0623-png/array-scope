# Checking accepted matrix bytes

A held write can be perfectly stable and carry the wrong number. The [stability monitor](STORE_WATCH.md) compares successive offers. The arithmetic monitor compares accepted bytes with dot products evaluated directly from the input matrices. Use both to separate a protocol error from a bad result.

![A split write and the cost of checking it](../examples/store_reference.svg)

## Reproduce the experiment

Use a C++17 compiler, Make, Python 3 and Node.js. Run these commands from the ArrayScope directory.

```sh
make port-capture-check
python3 -c 'print(14,4,11,*range(-55,56,2),*range(43,-44,-2))' |
  build/arrayscope --resume 1 --size 4 --bandwidth 3 --stage 8 \
    --stalls 1 --read-ready 101 --write-ready 001 --watch-store 1 --check-store 2
```

The second command runs a clean synthetic product with zero-based clocks. Look for 846 cycles, 616 checked bytes, zero wrong bytes, 154 reference dot products and a peak suffix of three bytes. Set `--check-store 1` to obtain the recompute baseline. Omit the flag or set it to zero to disable this monitor. Both active modes require `--resume 1` and work with tracing off.

Open [the replay](../tile-origin.html#storeReference) locally with its examples folder in place. Select **Stable error**, then **Transient**, then the two resets. The slider below the replay changes a separate clean sweep. Run `python3 -B examples/store_reference.py` to reproduce the recorded data and check it against the committed fixture. The script builds a temporary producer variant for fault injection. The production CLI has no injection switch.

## One clock changes the diagnosis

Each write carries up to three bytes in increasing address order. At clock 32 the sink accepts the first three bytes of C[0,0]. The next beat contains the end of that word and the first two bytes of C[0,1]. The expected value of C[0,1] is −1884, or `A4 F8 FF FF` in little-endian order. Flipping the low bit of A4 changes the result to −1883.

| Replay | Middle byte on clocks 33, 34, 35 | First stability error | First accepted error | Discarded prefix | Final C[0,1] |
|---|---|---|---|---|---|
| Clean | A4 A4 A4 | none | none | 0 B | −1884 |
| Stable error | A5 A5 A5 | none | 35 | 0 B | −1883 |
| Transient | A4 A5 A4 | 34 | none | 0 B | −1884 |
| Reset at 35 | A5 A5 reset | none | none | 3 B | −1884 |
| Reset at 36 | A5 A5 A5 | none | 35 | 2 B | −1884 |

A reset takes priority over a transfer on the same clock. Both retries use clean inputs and an unmodified producer. At 36, the discarded bytes belong to C[0,1]. At 35, they belong to C[0,0]. Only the later reset leaves evidence of an accepted error. Both retries finish with a clean final job.

## Where the expected value comes from

[StoreReference](../src/store_reference.hpp) runs after the sink accepts a beat. It decodes the tile ordinal using the configured traversal, including reversed odd rows in snake order and the supplied permutation for custom order. It uses the clipped width at the right edge. For tile-local byte offset `x`, divide `x // 4` by that width. The quotient and remainder locate the row and column relative to the tile origin.

The monitor evaluates the corresponding signed dot product in 64 bits from A and B, independently of the array accumulators, scheduler output and stored C. Converting to unsigned 32 bits before shifting selects byte `x % 4` without relying on signed right shift. It does no work on denied writes.

Mode 1 evaluates each touched word once per accepted beat. Mode 2 keeps the unused high bytes across stalls and transfers. An internal beat boundary inside a word costs mode 1 one extra dot product. Counting these cuts independently for each tile also explains why an aligned four-byte port needs no carry.

| Port bytes | Accelerator clocks | Recompute dots | Carry dots | Peak suffix bytes |
|---:|---:|---:|---:|---:|
| 1 | 2202 | 616 | 154 | 3 |
| 2 | 1155 | 308 | 154 | 2 |
| 3 | 846 | 308 | 154 | 3 |
| 4 | 645 | 154 | 154 | 0 |
| 5 | 564 | 242 | 154 | 3 |
| 8 | 381 | 154 | 154 | 0 |
| 9 | 399 | 210 | 154 | 3 |

The three-byte case reduces reference multiplications from 1,232 to 616. Both modes observe identical accelerator clocks at each width. The [port study](PORT_CAPTURE.md) explains the 8-to-9-byte reversal. Peak suffix counts only meaningful payload held between transfers. C++ allocates a 32-bit field. Metadata, counters, failure records and access to input matrices are additional costs. These figures describe model behavior and reference arithmetic. They give no CPU speedup, synthesis area or measured device timing.

## Diagnostics and limits

The JSON object `store_reference` accumulates `checked_bytes`, `wrong_bytes`, `dot_products`, scalar `products`, `peak_suffix_bytes` and `discarded_prefix_bytes` over all attempts. The discarded count includes only accepted bytes of unfinished words. Restart drops the suffix. The first mismatch remains in `first`, while `final_job_first` starts empty on each attempt. Each record gives clock, generation, tile ordinal, tile-local byte offset, global row and column, and expected and actual byte values. A null record means no mismatch in the observed scope.

[Tests](../tests/test_store_reference.py) flip the low bit at each of the 616 stream positions in a separate run per mode. Each mode locates all 616 faults at the expected clock and matrix coordinate. A separate Python schedule and packed product provide the oracle. Other cases cover widths 1–32, replacement with different dimensions at each of 100 clocks, all four partial-word lengths, clipped tiles, traversal variants, signed extremes and invalid options.

The monitor relies on the sink's contiguous transfer checks and trusts the job inputs and configuration. It cannot detect a missing transfer by itself, a bad byte that disappears before acceptance, or corruption inside the sink after acceptance. It records evidence without blocking publication of C. These tests exercise software only.
