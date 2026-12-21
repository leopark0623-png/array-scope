# When less prefetch wins

[Open the offline comparison](../pressure.html) · [Three synthetic jobs](../examples/blind.txt) · [Controller](../src/stream.hpp) · [Previous baseline](WINDOWS.md)

A read issued during a multiply may still own the shared port when a store needs it. How much can a controller save by declining a **new** prefetch? The test keeps the mesh, retry wait, cache and payload reservation fixed. Once the controller offers a beat, it must hold that beat through acceptance.

## Two ways to score a change

Each of 60 clean starts meets the 479-clock deadline with all three schedules. At each start, deny one accepted input beat per run. Each logical beat has equal weight. The viewer shows the 1,020 denials during retry. The table includes the other 2,170 as well.

| Policy | Earlier misses | Retry misses | Total late / 3,190 | Recovered | Newly late | Worst clocks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original two windows | 167 | 205 | 372 | — | — | 484 |
| Protect previous passes | 123 | 144 | 267 | 105 | 0 | 484 |
| Fewest misses | 111 | 113 | 224 | 153 | 5 | 483 |

Protection applies only to this finite set. It recovers 44 earlier cases and 61 retry cases. Minimizing misses recovers 56 and 97 respectively, at the cost of five newly late retries. The earlier group includes 12 misses in the initial observation interval and 155 after that interval but before retry.

## Reproduce a saved deadline

Build at the project root. This example applies the selected row to every address for a single replay. The sweep uses one row per address.

```sh
make all
table=2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:1,2:3:1,2:3:0,2:3:0,2:3:0
for caps in 2,3,2,3,2 2,3,2,3,1
do
  ./build/arrayscope --resume 1 --replace 1 --retain 1 --trace 1 --audit-output 1 \
    --size 2 --order row --cache 2 --stage 3 --capacity 188 --stalls 1 \
    --bandwidth 1 --read-ready 001101 --write-ready 01 --commit-ready 00100 \
    --update-split 2:3 --switch-cost 2 --reset-after 5 --read-bits 3 \
    --retry-table "$table" --repeat-after 6 --deny-read-at 329 --retry-caps "$caps" \
    < examples/blind.txt | python3 -c 'import json,sys; print(json.load(sys.stdin)["stats"]["cycles"])'
done
```

Expect **483**, then **478**. At offsets (0, 0, 2), tile 2, panel B, byte 0, both schedules lose the grant at 329 and complete the read at 332. Both clean runs take 473 clocks. Only the last transition changes, from two prefetched bytes to one.

| Elapsed clocks | Base | Protected | Change |
| --- | ---: | ---: | ---: |
| Through retry wait | 282 | 282 | 0 |
| Fixed work | 101 | 101 | 0 |
| Demand loads including holds | 14 | 15 | +1 |
| Waiting for prefetch after compute | 4 | 3 | −1 |
| Blocked stores | 78 | 76 | −2 |
| Waiting for publication | 4 | 1 | −3 |

The final store moves from clock 477 to 475. The first commit offer moves from 478 to 476, catching slot 477 instead of waiting for 482. Clocks start at zero. Elapsed time includes the acceptance clock. Fixed work covers 20 mesh clocks including holds, 80 accepted output bytes and one accepted commit.

For each of the original 205 late retries, subtract that start's clean phase counts. The totals across these failures are +498 demand, +328 drain, +6 blocked store and +468 commit clocks. These are signed differences. Drain increases in 145 cases and falls in 55. Commit waits increase in all 205. The counts describe where time went, without isolating causal effects between phases.

**Counterexample.** Choose *New miss* in the viewer. At (0, 1, 3), tile 4, B byte 1, the original prefetch at 404 becomes a demand load at 435. Completion shifts from 477 to 482. Denying clock 404 in both schedules would test different traffic.

## Match the fault before comparing time

The [replay](../examples/pressure.py) looks up each generation, target tile, panel, byte offset and width in each clean schedule. It verifies payload equality and rejects missing, duplicate, split or extra transfers. The chosen grant is suppressed at its own clean acceptance clock. The independent calendar compares every trace event, byte, occupancy and numerical result.

A denial before reset can change how much of the cancelled update transferred. Compared with clean runs, disturbed baselines remove 177 accepted beats and add 218 across those 2,170 cases. Compare each changed policy with the **same disturbed baseline** for those cases. All original fault targets remain present. Retry denials use the clean transfer set directly.

## Search and cost

The [search](../examples/cap_search.py) specializes to this 2 × 2 mesh, row order, 1 B per clock, two cache slots, 3 B of staging and masks 001101, 01 and 00001 rotated independently. Reset follows the fifth accepted update byte. The [two-window controller](WINDOWS.md) selects the same wait using three merged bits and actual reset parity. The cap table uses that address alone.

Six retry tiles require 4, 2, 4, 2, 3 and 2 new input bytes. With staging limited to three, the five useful maxima are 2, 3, 2, 3 and 2. Including zero gives 3 × 4 × 3 × 4 × 3 = 432 vectors. Candidates issue only whole beats. Each row must meet every clean deadline. Protection minimizes new misses first, then total misses. The second policy reverses those priorities. Ties use summed elapsed clocks including clean trials, then lexicographic vector order. Rows are independent because no retry action can change the earlier address. Twelve of 16 rows are reached. Other rows use the full limits.

Payload stays at **187 B under a 188 B budget**. A dense encoding adds 16 × 5 × 2 = **160 control bits** alongside the original 16 wait bits. Both selected tables use only three distinct vectors. The budget excludes controller state and decoding logic. These are model quantities. No synthesis, physical timing, energy or hardware measurements are available.

### A single extra clock reverses the result

The headline experiment assumes selection adds zero clocks. The [delay replay](../examples/cap_delay.py) charges one extra idle clock on every retry with both tables frozen. Protection now misses 4 clean starts and 656 disturbances. The other table still passes all 60 clean starts but misses 449 disturbances, including 210 new misses relative to the original baseline.

| Lookup cost | Best possible with knowledge of each future fault | Minimum with one vector per address | Fewest new misses possible |
| --- | ---: | ---: | ---: |
| 0 | 215 | 224 | 0 |
| 1 | 429 | 449 | 210 |

The [bounds](../examples/cap_bound.py) minimize each column separately. The first column of results permits a different vector for every individual trial. The table bounds keep clean starts on time and allow a fresh fit at each cost. Even knowing the future cannot beat 372 misses with one extra clock **within these fixed waits, splits and caps**. Both fitting and scoring use the same synthetic workload. Different masks, multiple losses and a pipelined controller remain open.

## Repeat the checks

```sh
make check
python3 -B examples/cap_search.py
python3 -B examples/check_caps.py
python3 -B examples/pressure.py
python3 -B examples/cap_delay.py
python3 -B examples/cap_bound.py
```

The standard suite regenerates the viewer's three schedules and tests invalid tables, blocked reads, wide beats and 72 seeded combinations of retry shape, order, stage and transfer width. The optional [calendar comparison](../examples/check_caps.py) checks every vector at both costs. Shifting the absolute retry start into the three periodic masks leaves 196,128 distinct phase and loss comparisons covering 2,808,000 outcomes with repetitions. Only the selected policies receive full C++ replay. The bounds use the checked software model.
