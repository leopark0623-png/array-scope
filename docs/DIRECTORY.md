# Paying for the controller lookup

The [packed controller](POLICY_ROM.md) can save storage yet scan the whole table to decide whether to wait. Can it skip unrelated rows without a second copy of the state machine?

Open [Table reads](../directory.html) from the extracted project. Start at family 26, clock 3. Then try family 62 and select the final clock. Each bar counts distinct aligned 32-bit words touched within one decision. The four-run summary stays fixed when selecting a single run or the extra bit-flip challenge.

## Layout

Both paths implement the same pruned tree. On an absent key or eligibility mismatch, both stop deferring for the rest of the job. The port still enforces all grant rules.

* The baseline scans from row zero through the first match, or through the last row on a miss. Row i leads to state i+1. Each row stores its parent.
* The [compiler](../verify/policy_rom.py) renumbers the tree in breadth-first order, preserving sibling order. All transitions out of a state are consecutive. The destination remains implicit. Format 3 replaces parent fields with cumulative transition counts. The [C++ model](../src/policy_rom.hpp) reads the packed directory directly, then scans only that state's interval.

For N rows there are N+1 states including leaves. Let w be the bit length of N, and k the number of future READY bits. The four-byte header follows the [original format](POLICY_ROM.md). The baseline payload is N × (w + k + 5) bits. The new payload contains max(0, N−1) × w directory bits followed immediately by N × (k + 5) row bits. Each row stores the offered slot, k+1 READY bits and the action. Only the final byte gets padding.

State s owns rows from end[s−1] inclusive to end[s] exclusive. The start at the root is zero. The last state has no children, so the last two ends both equal N. Neither is stored. The reader rejects decreasing ends, unreachable states, out-of-range values, duplicate observations and malformed lengths. A zero-row image is header-only. A one-row image needs no directory.

## Cost model

The profile records rows decoded, offset fields read and distinct aligned words touched per call. A word crossing a field boundary is counted once. A partial final word still costs one read. Each call starts cold with the header already decoded. Calls after fallback have zero reads. The counts exclude image validation, code, controller registers and accesses to matrix data. Directory offsets must be available before selecting rows. Two touches need not take two clocks.

The [Python checker](../examples/directory_study.py) collects all prefixes leading to waits, reconstructs row order from histories and forms sets of word addresses from bit positions. It never decodes the C++ image. It checks every lookup, the first fallback and the full parsed stream against replay. The capture reports a zero-based miss offset from the first decision, or −1 for no miss.

## Synthetic results

The [1,080 policies](../examples/directory.csv) cover four memory and receiver combinations per setting. There are 59,477 decision calls across the 4,320 original jobs. The main totals exclude the extra one-bit perturbation per setting.

| Metric | Linear scan | State directory |
|---|---:|---:|
| Sum of individually rounded image bytes | 63,783 | 63,335 |
| Rows decoded | 599,836 | 35,381 |
| Offset fields read | 0 | 64,267 |
| Word touches | 417,998 | 88,660 |
| Largest observed row count per call | 82 | 4 |
| Largest observed word count per call | 193 | 8 |
| Word touches on 1,080 extra bit flips | 17,353 | 5,769 |

Total word touches fell by **78.8%**. Whole-period previews have wide keys and weigh heavily in this sum. Excluding those cases gives 253,604 versus 72,249. Across settings, 974 used fewer words, 89 tied and 17 used more. Even a net improvement can hide local costs. Indexing touched more words on 5,125 individual calls.

* **Short table.** Family 26 with no preview has eight rows. The directory takes 28 bits. Its first five-bit row crosses the 32-bit boundary by one bit. At clock 3 both layouts compare one row, yet the indexed version touches two words. Across the four paths row comparisons fall from 90 to 21 while words rise from 37 to 43.
* **Wide key.** Family 62 with full preview has 82 rows. The four paths drop from 8,842 to 390 word touches. The 567-bit directory replaces 574 bits of parent fields.
* **Miss.** In family 101 with five future bits, select the changed receiver. The first unmatched lookup occurs at clock 14. Later decisions perform no table reads. The earlier waits still affect [completion](POLICY_ROM.md).

These are bit-address model results for specific tables and paths. The maxima are observed values. No bound of four rows is imposed on arbitrary policies. No measured CPU speedup, hardware timing, synthesized area or power follows from these counts.

## Reproduce

Use Make, C++17, Python 3.10+ and Node.js in the extracted directory. The first check regenerates the source wait schedules. The remaining checks use the published witnesses.

```sh
make build/arrayscope build/preview
python3 -B examples/preview_study.py --check
python3 -B examples/directory_study.py --capture 26
python3 -B examples/directory_study.py --check
python3 -B examples/directory_view.py --check
PYTHONPATH=.:tests python3 -B -m unittest test_directory test_policy_rom test_preview
node tests/directory.cjs
```

Each capture contains nine settings with five profiles each, in A1, A2, B1, B2 and modified A1 order. Each triple represents rows, offsets and words. The [boundary tests](../tests/test_directory.py) include 512 waits with a 64-bit READY window, reordered siblings, empty ranges and invalid directory entries.
