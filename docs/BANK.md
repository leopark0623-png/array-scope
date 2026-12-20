# Inside the output bank

An accelerator can put the right bytes on its bus and still publish the wrong matrix. The [output viewer](../bank.html) follows a partial INT32 write through cancellation, a shape change and the next commit. Select **Partial word** to follow byte address 5.

## Reproduce the clean run

Run these commands from the project root with a C++17 compiler, Python 3.10+ and Make.

```sh
make all
./build/arrayscope --resume 1 --replace 1 --trace 1 --audit-output 1 \
  --reset-at 8 --size 2 --bandwidth 3 --write-ready 01 --commit-ready 00001 \
  < examples/bank.txt > build/bank.json
python3 -B verify/stores.py examples/bank.txt build/bank.json
```

The checker reports a commit at clock 19. Both hex strings are `0c00000020000000`. A wrong stored byte, a wrong published byte or a difference between the reconstructed bank and the final matrix produces a nonzero exit. Invalid protocol records also fail.

## Three observations

1. The port offers hex bytes in tile order. The [Python checker](../verify/stores.py) computes each signed dot product with Python integers, packs it into four little-endian bytes and groups global row-major addresses by tile. This gives the expected bytes even for an output that reset will cancel.
2. The [C++ sink](../src/sink.hpp) records the address and value just written to its pending bank. Each accepted byte appends one `[clock, byte_address, value]` triple to `stores`. The clock identifies the generation through the port trace. A held transfer adds no entries. Reset keeps the diagnostic history but discards pending data.
3. The consumer sees a complete matrix only after commit. The checker compares the published matrix with both the independent product and the surviving writes. A discarded write can be wrong without affecting the final matrix. A changed snapshot with correct stores identifies a later discrepancy.

The audit consumes host memory proportional to accepted output bytes, up to two 128 × 128 INT32 matrices or 131,072 triples. It adds no simulated clocks. The default trace omits this field. The tap observes assignments in the software model. It cannot observe every possible subsequent change to storage or establish that a physical device kept its outputs isolated.

## The experiment

The [synthetic input](../examples/bank.txt) first produces a 1 × 2 result of −16256 and −8192. Its replacement produces a 2 × 1 result of 12 and 32. The [study](../examples/bank_study.py) compiles a temporary variant that retains the last accepted byte when reset interrupts a word. The next write to that same linear address incorrectly uses the retained byte. The normal executable has no fault switch.

| Clock | Event with a three-byte port and reset at 8 |
| ---: | --- |
| 7 | The second beat writes bytes FF 00 E0 at addresses 3, 4 and 5. It crosses a word boundary. |
| 8 | Reset discards six bytes. Address 5 belonged to the old C[0,1]. |
| 15 | Both ports send 00 on lane 2 for address 5, now in C[1,0]. Only the injected variant stores E0. |
| 19 | Commit exposes 20 E0 00 00 instead of 20 00 00 00. The error is 224 × 256 = 57,344. The value changes from 32 to 57,376. |

The [recorded sweep](../examples/bank.js) includes each reset clock through one clock after completion. The first job's duration varies with port width. Each row counts **paired** clean and injected simulations.

| Bytes per beat | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pairs | 26 | 16 | 16 | 11 | 11 | 11 | 11 | 11 |
| Changed output | 12 | 4 | 4 | 0 | 2 | 2 | 2 | 0 |

All 113 pairs have identical external port traces. In 26 pairs, the injected error reaches the output. Widths 4 and 8 always end on complete words in this experiment. These counts describe coverage of the chosen fault and inputs. They do not estimate failure rates. Equal old and new byte values could hide the substitution.

At width 3, reset at clock 9 cancels the last ready write. Reset at 14 cancels a ready commit even though all eight bytes have arrived. At 15 the old result is already published and no replacement runs.

## Regression

```sh
python3 -B examples/bank_study.py > build/bank.js
cmp examples/bank.js build/bank.js
python3 -B -m unittest discover -s tests -p test_stores.py -v
node tests/bank.cjs
make check
```

The [tests](../tests/test_stores.py) also check 72 seeded job pairs with changing dimensions, three traversal orders and six port widths. Turning the tap on and removing only its records must reproduce the original JSON values. The [browser checks](../tests/bank.cjs) exercise every selection. The checker audits output transfers and commit metadata. Use the independent [service calendar](../tests/test_replace.py) to verify the entire schedule.
