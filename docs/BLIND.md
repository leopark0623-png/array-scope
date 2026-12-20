# One clock of patience under periodic backpressure

[Open the offline comparison](../blind.html) · [Synthetic input](../examples/blind.txt) · [Solver](../blind.py) · [Regression](../tests/test_blind.py)

A controller must choose its memory layouts before it knows the phase of the memory port. Can it finish in 467 clocks? With immediate retries, each offset has some layout that meets the deadline, yet no single layout sequence meets it for every offset. Allowing a one-clock pause before the retry closes that gap in this example.

## Inspect the evidence

Open the viewer at offset 4. The first result remains available when reset interrupts the update at clock 276. At clock 277 the nominal run accepts a read. The paced run deliberately waits. Move the cursor through both retries or use the deadline slider to check which plans meet the target at every offset.

| Layout policy | 0 | 1 | 2 | 3 | 4 | 5 | Worst |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nominal, chosen for offset 0 | 465 | 464 | 463 | 462 | 473 | 472 | 473 |
| Shared, chosen for worst time | 471 | 470 | 469 | 468 | 467 | 466 | 471 |
| Paced, shared with one idle clock | 465 | 464 | 463 | 462 | 467 | 466 | 467 |
| Phase known, immediate retry | 465 | 464 | 463 | 462 | 467 | 466 | 467 |

The first three policies choose one sequence of three layouts before launch. The last row chooses separately for each offset and uses no deliberate wait. For immediate retry, taking the worst of the six individual optima gives 467. Minimizing the worst time of a common sequence gives 471. The order of those operations matters. The paced row searches a larger action set and happens to match the phase-known row.

All jobs use a 2 × 2 mesh, row order, periodic compute holds and one byte per accepted transfer. The shapes M × K × N are 4 × 2 × 6, 1 × 1 × 5 and 5 × 1 × 4. The [two output banks](RETENTION.md) reserve 96 + 80 B. The 188 B budget leaves 12 B for 4 B input slots and staging. Changing layouts costs two clocks. Nominal and paced both keep two slots and 3 B of staging. Shared expands the stage to 4 B for the retry. Every plan cancels on the edge following the fifth accepted update byte. Absolute reset times come from this event and can differ by phase. An implementation could count accepted bytes without knowing phase.

## Why a later start can finish earlier

At offset 4 the two fixed-layout runs each read 53 B and write 181 B in total. The paced retry prefetches 12 B instead of 9 B. Its changed alignment with the repeating read and write windows reduces foreground loads and eliminates waits for held prefetch offers to drain.

| Mutually exclusive retry clocks | Immediate | Paced |
| --- | ---: | ---: |
| Deliberate wait | 0 | 1 |
| Foreground load | 16 | 10 |
| Compute and hold | 20 | 20 |
| Drain | 3 | 0 |
| Store | 156 | 158 |
| Commit | 1 | 1 |
| Total after reset | 196 | 190 |

The nine fewer blocked clocks in the viewer count unaccepted offers. Those can overlap compute and hold, so the phase totals above give the elapsed saving of six clocks.

**Counterexample.** Change only the write mask from 010101 to 101010 before applying the common shifts. With the same two slots and 3 B stage, waiting one clock now increases the worst time from 472 to 476. The [relative-phase test](../tests/test_blind.py) checks both families in C++. The planner assumes a known relationship between the masks.

## Reproduce

From the project root, build the model and print all four rows. The shell function below replays offset 4. It rotates the read mask 001101 left four places, leaves the alternating write mask unchanged and requests reset at 276.

```sh
make
python3 -B examples/blind_study.py
offset_four() {
  ./build/arrayscope --resume 1 --replace 1 --retain 1 --trace 1 --audit-output 1 \
    --size 2 --order row --cache 2 --stage 3 --capacity 188 --stalls 1 \
    --bandwidth 1 --read-ready 010011 --write-ready 010101 --commit-ready 1 \
    --reset-at 276 --retry-wait "$1" < examples/blind.txt
}
offset_four 0
offset_four 1
make build/blind
python3 -B -m unittest discover -s tests -p test_blind.py -v
make check
```

## Exact search and its limits

The [service calendar](../tests/test_replace.py) computes the duration of each cold job for a given starting residue and layout. The [search](../blind.py) reduces repeated masks to their shortest periods and takes the least common multiple P. A common rotation covers all P possible start offsets. The reset clock advances readiness just like a transfer clock.

1. After each job, group paths for the same policy by their next absolute clock modulo P. Within a group, future service is identical for any common continuation. Only the largest **elapsed** time can determine the worst case.
2. Subtract the largest elapsed time from all surviving values and keep it separately. Prefixes with the same last layout and identical normalized maps differ by a constant under every continuation. Retain the lower maximum, then fewer changes, then the earlier layout sequence. In this case 36 two-job prefixes reduce to 23 states.
3. At the retry, try delays from zero through P − 1, subject to the caller's limit. Adding a complete period preserves all future handshakes and increases latency. Rank final plans by worst time, number of changes, wait length and layout sequence. Replay the winner without grouping to recover all reset and finish clocks.

The [C++ enumerator](../tests/blind.cpp) independently finds the reset from accepted stores and runs 216 layout sequences × 6 waits × 6 offsets. The Python tests compare all 7,776 elapsed times and reset clocks, the winning plans at each wait limit and the signed results checked by the driver. They also compare compressed search with full enumeration on 16 seeded workloads. The demo uses [checked C++ replays](../examples/blind_study.py).

The solver is for small problems with up to 32 layouts, 128 joint phases and the [partition study](PARTITION.md) input limits. Jobs and masks are known in advance apart from the common shift. The 467-clock deadline is an illustrative constraint. These synthetic simulations give no bound for arbitrary memory stalls, physical device timing or RTL equivalence.
