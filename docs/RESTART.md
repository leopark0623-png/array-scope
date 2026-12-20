# A stale byte across reset

A reset that coincides with a ready signal must win. Otherwise a cancelled request might change a later computation, even when the external bus trace and final matrix look right. This experiment injects that failure in a disposable C++ copy. The normal simulator passes the same checks without the injection.

[Explore the reset clocks](../restart.html) · [Reduced input](../examples/restart.txt) · [Generated observations](../examples/restart.js)

## Reproduce

From the project root, with a C++17 compiler, Python 3 and Node.js installed, run

```sh
make all
python3 -B examples/restart_study.py
python3 -B -m unittest discover -s tests -p test_restart.py -v
node tests/restart.cjs
make check
```

The [study](../examples/restart_study.py) builds a temporary variant, prints the winning input and replay data, then removes that build. The full check also regenerates the observations and compares them byte for byte. Open the HTML file locally with its examples folder in place. The viewer displays recorded C++ runs.

To inspect the clean reduced replay directly, run

```sh
./build/arrayscope --resume 1 --replace 1 --inspect 1 --trace 1 \
  --reset-at 29 --size 2 --order snake --cache 2 --bandwidth 3 \
  --stage 6 --stalls 1 --read-ready 001 --write-ready 01 \
  --commit-ready 001 < examples/restart.txt
```

## What to inspect

Clock indices start at zero. The faulty variant saves lane 1 of an outstanding first A prefetch beat if the read mask opens at reset. It substitutes that byte inside the next A buffer after the new transfer succeeds. The simulated bus itself still carries the correct data.

| Reduced clock | Observation |
| --- | --- |
| 27 and 28 | The old job offers bytes d9 da db twice. Neither transfer is accepted. |
| 29 | The read mask opens. Reset cancels the offer and discards eight unpublished output bytes. |
| 30 to 32 | The new job requests 24 25 26 in hexadecimal. The transfer succeeds at 32. |
| 37 | Cell (0,0) should forward 37. The injected build forwards −38, the old job's original A[6,1]. |
| 44 | Both runs commit 224. The zero in B[1,0] masks the bad product. |

Set the middle entry of the new B column to 1. The clean dot product becomes 36 × 2 + 37 × 1 + 38 × 4 = 261. The injected build produces 186. The first wrong register was observable before either output was published.

## Why the reset must move

| Input | Old M × K × N | New M × K × N | Reset | First wrong edge | Total clocks |
| --- | --- | --- | ---: | ---: | ---: |
| Seed | 7 × 4 × 6 | 5 × 4 × 5 | 188 | 208 | 348 |
| Reduced, fixed clock | 5 × 4 × 1 | 1 × 3 × 1 | 188 | None | 48 |
| Reduced, wrong row | 5 × 4 × 1 | 1 × 3 × 1 | 17 | 25 | 33 |
| Reduced, same row | 5 × 4 × 1 | 1 × 3 × 1 | 29 | 37 | 45 |

The shorter 33-clock run is misleading. It substitutes −46 from original row 4 and discards no output. The 45-clock case retains original row 6, now at local row 4. The [tests](../tests/test_restart.py) also give the two rows identical packets in the seed. A payload-only comparison would accept the wrong source even with pending writes.

The [reducer](../verify/restart.py) preserves a suffix of old rows and a prefix of new rows, plus prefixes of columns and reduction terms with K at least three. It requires a pending output, two denied clocks and a would-be acceptance on a mesh hold at the final row's first A beat. It uses the [independent calendar](../tests/test_replace.py) to rank 1,500 eligible pairs, rotating the ready masks by the absolute restart time. It replays the winner twice on both builds, checking the port calendar, matrix, commit, generation, first cell, field, byte lanes and original operands. A trace disagreement stops the experiment. A separate clean C++ search checks the shortest time, pruning with a lower bound of eight post-reset clocks.

The 45-clock minimum applies only to these crops, fixed service masks, fixed hardware parameters and this fault. The study sweeps every reset position from 0 through 48 on the reduced pair and separately checks clock 188. This is a synthetic software experiment. It provides no RTL, physical timing or device reliability evidence.
