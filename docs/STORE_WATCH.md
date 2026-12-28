# Checking a held store without a clock log

[ArrayScope](../README.md) · [Toggle the bits at clock 19](../tile-origin.html#storeWatch) · [Full port oracle](PORT_CAPTURE.md)

A producer must keep an offered write stable until the receiver takes it or reset cancels it. Comparing only delivered words misses a temporary change. The C++ stream now samples the C channel before a successful transfer clears the offer. It can report the first unstable clock with tracing disabled.

![The first byte changes for one clock. Changing 04 to 05 trips both checks. Changing 04 to 0B trips only the exact check.](../examples/store_watch.svg)

## Run it

Use C++17, Python 3.10+, Make and Node.js 18+. From the project directory, run the following commands.

```sh
make port-capture-check
python3 -c 'print(14,4,11,*range(-55,56,2),*range(43,-44,-2))' | \
  build/arrayscope --resume 1 --bandwidth 8 --stage 8 --stalls 1 \
    --read-ready 101 --write-ready 001 --watch-store 2
```

Look for `store_watch` in the JSON. The clean run makes 146 comparisons, has no cancelled wait and reports seven payload bits. Change the last argument to 1 for the exact 64-bit comparison. Mode 0 is the default and preserves the old output. In both enabled modes check that `first` is null and `pending` is false. A recorded failure is diagnostic and does not terminate the computation.

Open `tile-origin.html` from the extracted ZIP. In **Held write**, try **Four-bit escape** and deselect any one of the four highlighted positions. The indexed check now catches the change. **Inspect the original transfer** returns to the clean trace. The bit controls simulate a fault at the observer input and never modify the stored run.

## One outstanding offer

[StoreWatch](../src/stream.hpp) retains the first refused C beat. Each following clock checks validity, generation, tile, byte offset, length and either the data or its signature. Comparison includes the accepting clock. A longer wait keeps the original reference. A reset cancels a pending comparison before checking the incoming beat. The first failure remains visible across retries. A new offer after acceptance or reset has no obligation to match the previous one.

At clocks 18 and 19, the first store waits. It transfers at 20. The [mutation test](../tests/test_port_capture.py) builds temporary copies that flip a mask after each refusal on that first beat. Both copies deliver the original bytes, including the first byte 04, and give the same final matrix and compact mesh record. A reset at 19 cancels the comparison. Resetting at 20 preserves the failure already observed at 19.

| Mask | First byte at 19 | Exact | Indexed | Full port oracle |
|---|---|---|---|---|
| 01 | 05 | Lane 0 at 19 | Signature change at 19 | Mismatch at 19 |
| 0F | 0B | Lane 0 at 19 | Miss | Mismatch at 19 |

## Why seven bits work, and where they fail

Number the data bits from zero, starting at the low bit of the first byte. For every set bit at position *i*, XOR the label `2*i + 1` into a running signature initialized to zero. The low bit records parity and the upper bits record the XOR of positions. A changed set of bits contributes the XOR of its labels.

- Any odd number of changes toggles parity.
- Two different positions have different labels, so their XOR cannot be zero.
- Positions 0, 1, 2 and 3 contribute `1 ^ 3 ^ 5 ^ 7 = 0`. This explains the 0F miss.

For an arbitrary 64-bit payload, a deterministic summary that detects every one- and two-bit change needs at least 65 distinct values. Consider the all-zero word and each one-hot word. Every pair differs in one or two bits. Six bits encode only 64 values. Seven suffice here, even with three-bit detection. This argument assumes a fixed header and no reference data available from another source.

## Verification and cost

The [C++ sweep](../tests/store_watch.cpp) replays three wait/wait/accept windows taken from independently audited synthetic jobs. It changes one through four distinct bits only on the middle clock. The [Python check](../examples/store_watch.py) counts four-bit escapes independently by grouping unordered position pairs with equal XOR. Two different pairs in one group cannot share a position. Each escaping set appears in three pairings, so divide the pair-of-pairs count by three.

| Case and clocks | Width | Exact / indexed payload bits | 1–3 bit trials | 4-bit trials | Indexed misses |
|---|---:|---:|---:|---:|---:|
| 0, 18–20 | 8 B | 64 / 7 | 43,744 | 635,376 | 10,416 |
| 1, 18–20 | 9 B | 72 / 8 | 62,268 | 1,028,790 | 11,326 |
| 1, 39–41, partial store | 1 B | 8 / 4 | 92 | 70 | 14 |

The exact checker flagged all 1,770,340 mutations on the changed clock. All 21,756 indexed misses involved four bits. These are exhaustive counts within each selected window, not failure rates for hardware. The sweep replays the port observations. Only the two temporary producer mutations above run the full modified C++ job.

The case 0 log carries 1,784 C payload bytes including repeated offers. The live checker needs one reference. The reported bit count is the logical width for the widest refused beat observed in a run. Neither mode includes common header fields, waiting state, counters or diagnostic storage in this number. The indexed implementation uses a C++ integer. The comparison says nothing about C++ object size, gate count, timing or power. It trades data storage for XOR logic and loses exact byte localization.

A separate all-ones 128 × 1 by 1 × 128 regression uses a 16 × 16 mesh, one byte per transfer and write mask 01. It completes in 134,144 model clocks with 65,472 comparisons and no recorded failure. The full JSON trace hits the existing 100,000-clock guard. The live checker also runs against the 240 clean configurations and 457 reset positions in the port audit.

**Scope.** This checker enforces stability only. It cannot reject an initially incorrect offer that stays unchanged, guarantee eventual acceptance, or validate arithmetic. Keep the independent reference for those data checks. No synthesis, physical measurements or RTL simulation are claimed.
