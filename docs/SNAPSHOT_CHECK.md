# Did the output bank change the accepted data?

A producer can send a wrong number, and the bank can write the right number to the wrong address. A mismatch against the mathematical product alone cannot separate these faults. The new check compares the accepted stream with the visible matrix at each successful publication, even with the clock trace off.

![Two histories with identical visible matrices](../examples/snapshot_check.svg)

## Reproduce

Run from the project folder with a C++17 compiler, Make, Python 3 and Node.js.

```sh
make port-capture-check
echo '4 1 4  1 2 -1 1  4 5 6 7' | build/arrayscope \
  --resume 1 --size 2 --order snake --bandwidth 3 --stalls 1 \
  --write-ready 001 --check-store 2 --snapshot-extra 1
python3 -B examples/snapshot_check.py
```

The clean command multiplies a column by a row. It publishes 16 words at zero-based clock 86, with a 64-byte known prefix and zero changed bytes. The Python example compiles a temporary C++ variant that flips selected bytes at the producer and exchanges two whole words inside the pending bank just before commit. It regenerates the observations in memory and checks them against the saved fixture.

Extract the project ZIP and open [the output bank replay](../tile-origin.html#snapshotCheck) locally. Compare **A** and **B** at zero and one extra record. The lab view reconstructs the injected inputs for teaching. The checker never receives the injection settings.

## Two runs with the same final answer

Both runs flip the low bit of C[0,0] from 4 to 5. C[0,1] and C[3,1] both start at 5. A flips C[0,1] to 4. B flips C[3,1] to 4 and swaps those two words in the bank. With tracing off and the first error alone retained, both runs produce identical JSON, including the same two wrong bytes relative to the reference. Storing one additional exception proves that A preserved every accepted byte and B changed two.

The **Restored result** case flips both 4 and 5 at the producer and exchanges them in the bank. The final product is correct. The bank changed two bytes, which is visible even with zero extra records.

| Synthetic case | Wrong accepted bytes | Wrong published bytes | Changes with 0 extra | 1 extra | 2 extra |
|---|---:|---:|---:|---:|---:|
| Clean | 0 | 0 | 0 | 0 | 0 |
| Swap unequal words | 0 | 2 | 2 | 2 | 2 |
| Swap equal words | 0 | 0 | 0 | 0 | 0 |
| A | 2 | 2 | 0–2 | 0 | 0 |
| B | 2 | 2 | 0–2 | 2 | 2 |
| Restored result | 2 | 0 | 2 | 2 | 2 |
| Three bad bytes | 3 | 4 | 1–5 | 1–3 | 2 |

## Reconstructing the known prefix

Enable `--snapshot-extra N` with either [accepted-byte mode](STORE_REFERENCE.md) and `--resume 1`. Omitting the option disables the check. Zero enables it and reuses the first accepted mismatch for the current job. Values up to 64 retain that many additional mismatches in transfer order. Each extra record contains a 16-bit byte position and an 8-bit accepted value. The largest position is 65,535 for a 128 × 128 INT32 output. These are field widths. C++ padding, allocated capacity, counters, job operands and report storage cost extra.

At publication [StoreReference](../src/store_reference.hpp) visits coordinates in transfer order and recomputes one dot product per output word directly from the inputs. It substitutes recorded exceptions for the mathematical bytes. If all exceptions fit, this reproduces every accepted byte. Otherwise, the known prefix ends immediately after the last retained exception. Each attempt starts a new log. An aborted attempt contributes no publication, while an initial retained result and its eventual replacement each get a report. The pre-existing stream-wide first error remains available separately.

For a prefix with **d** definite changes and a remaining tail of **t** bytes, let **a** and **v** count accepted and visible tail bytes that differ from the reference. Then

```text
d + |a − v|  ≤  total changed bytes  ≤  d + min(t, a + v)
```

Pairing as many errors as possible at identical locations with identical values attains the lower bound. Spreading errors across distinct locations first and choosing different incorrect values on overlaps attains the upper bound. This argument permits arbitrary byte corruption. A narrower fault model may exclude some possibilities.

Read `snapshot_check.publications` in commit order. The report gives clock, generation, additional dot products, counts versus the reference, saved exceptions, known prefix length and the interval `changed_min` through `changed_max`. A positive minimum proves a change. A zero maximum proves byte equality. Otherwise a zero minimum is inconclusive. `first_in_prefix` gives the first known change in stream order, its matrix coordinates, byte lane and values. A null witness can coexist with a positive lower bound when only counts establish a difference.

## Independent checks and limits

- [Black-box tests](../tests/test_snapshot_check.py) exercise all 120 unordered word pairs in the clean 4 × 4 case. All 116 unequal swaps were detected. Four equal swaps left the data unchanged. The existing acceptance check stayed clean throughout.
- A separate Python oracle packs complete accepted and published matrices. It checks clipped tiles, four traversal orders, all byte lanes, the largest address, aborted commits, retained results and replacement with new dimensions.
- The [one-word driver](../tests/snapshot_domain.cpp) uses a zero reference and bytes from {0, 1, 2}. Python groups all 81 × 81 accepted and visible word pairs by observable evidence for each of four budgets. The reported endpoints match the enumerated minimum and maximum in all 26,244 trials. This exhausts that small domain only.
- The check trusts the input operands, configured traversal and sink sequence checks. It observes a snapshot at commit. It cannot detect a transient internal change that leaves no difference, identify the faulty circuit, or prove that equal-valued words took the correct route. The check is passive and does not prevent publication. All results are software simulations. No physical area, execution speed or RTL timing is inferred.
