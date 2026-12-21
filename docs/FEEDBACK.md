# When three early reads change a retry decision

[Edit the retry table](../feedback.html) · [Synthetic jobs](../examples/blind.txt) · [Planner](../feedback.py) · [Controller](../src/stream.hpp)

The first matrix stays visible while a second matrix is being written. Reset cancels the update immediately after its fifth accepted byte. A third matrix must finish within **479 clocks of launch**, including both earlier jobs. Read, write and publication windows have unknown independent starting offsets.

The [best static plan](ALIGNMENT.md) misses this deadline on 12 of 60 starts. Its worst time is 482 clocks. A decision based on four observed bits meets the deadline on **all 60**. There is a catch. If the controller needs an extra clock to respond, even a new search gives 482 again.

## Try a wrong decision

Open the editor from the extracted project. Click the **001 / even** cell to change Wait 1 to Now. Start (0, 0, 4) finishes in 481 clocks instead of 471. Restore the optimum and inspect **001 / odd**. Start (0, 1, 1) takes 479 clocks immediately and 484 after a pause. The same early reads can call for opposite decisions.

The editor combines two checked C++ runs per start with identical layouts and reset events. Each cell applies to all five matching starts. Only 4 of the 4,096 assignments to the 12 reachable cells meet the deadline. This count concerns binary waits with the displayed layouts. It excludes changes to the layout sequence and longer waits.

## Signals available to the controller

The workload is the [independent alignment experiment](ALIGNMENT.md) with masks 001101, 01 and 00001. The 2 × 2 mesh uses row order, periodic compute holds, 1 B per accepted transfer, a 188 B payload budget and two clocks per layout change. The scheduler selects the first two layouts before launch. In this example the winning policy keeps two cache slots and 3 B of staging for all three jobs. This reserves 187 B including both output banks.

1. On clocks 0, 1 and 2, shift in a one for an accepted input read and zero otherwise. The oldest bit is most significant. A held offer contributes zero. These three clocks always offer reads here because the first A panel has four bytes.
2. Count accepted update bytes. Arm reset on the next edge once the count reaches five. Use the parity of that reset edge, before advancing the clock. The observer belongs to the controller outside the cancelled computation.
3. Use address `2 * history + parity` to select the retry layout and idle time. Discard the update and restart from cold input storage. Port phases continue through reset, setup and waiting.

The table has 16 entries. Six distinct read histories times two parities reach 12 entries. The other four default to the update layout with no wait. In this example the only varying output is one wait bit, so the decisions fit in a 16-bit truth table plus the four address bits. That logical count excludes the event counter, capture control, decoding, routing, payload and other state. The general C++ table stores complete layout and wait triples.

| Observation | Allocated rows | Reached | Worst clocks |
| --- | ---: | ---: | ---: |
| None | 1 | 1 | 482 |
| Reset modulo 30 | 30 | 8 | 482 |
| First read bit and reset parity | 4 | 4 | 482 |
| First two read bits and reset parity | 8 | 8 | 482 |
| First three read bits only | 8 | 6 | 482 |
| First three read bits and reset parity | 16 | 12 | **479** |

The number of rows alone is a poor predictor of usefulness. With the editor's layouts, starts (0, 0, 4) and (3, 0, 4) both reset at clock 280. The first has history 001 and needs the pause to finish in 471 instead of 481. The second has history 101 and needs immediate retry to finish in 476 instead of 481. Even the exact reset clock cannot distinguish these two cases.

## Why the bound is exact for this model

For each pair of initial layouts the [Python solver](../feedback.py) computes the observations and reset edges of every start. It groups starts by observable address, then minimizes each group's maximum finish over retry layouts and waits. Different cells have independent decisions. Taking the largest of these minima and choosing the best initial pair therefore solves the shared-policy problem. Inside a cell ties prefer no layout switch, a shorter delay and then the earlier layout. Prefix ties prefer no initial switch and then layout order. All possible layouts, including unreachable table entries, must fit the same capacity.

A complete extra service period preserves future handshakes and costs 30 clocks. The normal search covers waits 0 through 29. The delayed variant covers 1 through 30, modeling an extra non-overlapped clock after setup. Its best worst time is 482, with five late starts for the selected plan. A hypothetical controller allowed to choose **all three** layouts and the delay separately for every starting triple has a worst optimum of 479. The four-bit policy matches that lower bound for this workload.

## Reproduce

Run from the project root with a C++17 compiler, Python and Node.js.

```sh
make all build/blind
python3 -B examples/feedback_study.py
python3 -B -m unittest discover -s tests -p test_feedback.py -v
node tests/feedback.cjs
make check
```

For a single run at (0, 0, 4), use the unshifted read and write masks and rotate the commit mask left four places. The following command runs the controller without supplying a reset clock or a chosen row.

```sh
table=2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:1,2:3:1,2:3:0,2:3:0,2:3:0
./build/arrayscope --resume 1 --replace 1 --retain 1 --trace 1 --audit-output 1 \
  --size 2 --order row --cache 2 --stage 3 --capacity 188 --stalls 1 \
  --bandwidth 1 --read-ready 001101 --write-ready 01 --commit-ready 10000 \
  --update-split 2:3 --switch-cost 2 --reset-after 5 --read-bits 3 \
  --retry-table "$table" < examples/blind.txt
```

Expect reset at 280, history 1, address 2, one wait and 471 elapsed clocks. The [trace checker](../verify/retention.py) derives the address from a separate reference calendar and checks every edge, accepted store and published matrix. The [regression](../tests/test_feedback.py) also groups the [open-loop C++ grid](../tests/test_alignment.py) by observable inputs and independently checks the optima for all six budgets across three commit masks. The [editor test](../tests/feedback.cjs) enumerates the binary tables.

These are synthetic, periodic simulations. The lower bound assumes known jobs, a fixed cancellation rule and no further disturbance. A controller that takes longer than the reset edge or encounters irregular service requires separate validation. No RTL timing, physical area or hardware throughput is inferred.
