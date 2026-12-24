# When can the next pass reuse an input byte?

[ArrayScope](../README.md) · [Replay the overwrite](../refill.html) · [Serial model](SPLIT_K.md) · [Project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

Two C++ executions finish after 11 clocks, read four bytes and write four bytes. One returns **31**, the other **35**. A controller that tracks elapsed time can overwrite input data while the mesh is stalled. The working controller tracks how many mesh steps have actually completed.

## Reproduce the first difference

Extract the ZIP and open [refill.html](../refill.html) locally. Choose **First difference**, then move to clock 4 and finally clock 10. For the performance comparison, start at depth 64 and toggle **Best depth per design**.

From the project root, use a C++17 compiler, Make, Python 3.10+ and Node.js 18+.

```sh
make refill-check
python3 -B -m unittest discover -s tests -p test_refill.py -v
echo '1 2 1 1 6 1 1 1000 -1 1 2 3 5 7' | ./build/split-k --refill dual
```

The command computes [2, 3] times the column [5, 7] in two passes. The [experiment](../examples/refill_study.py) compiles a temporary fault variant that uses elapsed clocks for the release decision. It also checks that the independent reference reports the first divergence on clock 3. The production executable has no fault switch.

| Clock | Correct release | Elapsed-time fault |
| ---: | --- | --- |
| 0–1 | Load 2 and 5 | Load 2 and 5 |
| 2 | Hold mesh | Hold mesh |
| 3 | Protect 5 during another hold | Replace 5 with 7 |
| 4 | Read 2 × 5 | Read 2 × 7 before replacing 2 |
| 8 | Read 3 × 7 | Read 3 × 7 |
| 10 | Publish 10 + 21 = 31 | Publish 14 + 21 = 35 |

## The release rule

The [C++ controller](../src/split_k.cpp) writes next-pass data into the same arrays the mesh reads. A byte crosses the mesh boundary exactly once per pass. A[r,q] enters at enabled step r + q and B[q,c] enters at q + c. The internal registers then forward these values without rereading the panel.

Let t count completed mesh steps **before** the current edge. For a physical offset i in a packed panel of row stride s, the injection step is floor(i/s) + (i mod s). The controller permits an in-place beat only when **every destination byte has injection step strictly less than t**. This avoids relying on same-address read/write behavior. Use the old depth as the stride of A when checking liveness. Use the next depth when packing the new A rows, which can be shorter on the last pass. B always has stride N.

An independent [Python checker](../verify/split_k.py) enumerates the actual boundary addresses for each enabled step and retains the set already consumed. It never uses the maximum-offset release formula. It checks the entire exposed event sequence, merged prefix dots, traffic and final matrix. The [regressions](../tests/test_refill.py) include interrupted fills, every reset position in small jobs, short readiness masks, odd panel tails, 4,096 terms, insufficient budgets and single-pass operation.

## What each design pays for

Use the [serial input format](SPLIT_K.md#reuse-the-executable). Omit the option to preserve serial behavior. In every refill mode the first pass loads A then B. During a nonfinal pass, one next-panel beat of up to eight bytes can transfer alongside a mesh step. Finish both activities before merging. There is no lookahead beyond the next pass.

| Option | Refill order | Operand reservation for multiple passes | Port rule |
| --- | --- | ---: | --- |
| None | After merge | D(M+N) | Serial |
| `--refill shared` | B then A | D(M+N) | One port per side, mesh has priority |
| `--refill a-first` | A then B | D(M+N) | One read and one write per side |
| `--refill dual` | B then A | D(M+N) | Same ports as A first |
| `--refill ping` | B then A | 2D(M+N) | Separate input slots, swap after fill |

Each side's read port represents an entire boundary vector. The transfer model uses a same-cycle service mask. A blocked beat keeps its offset until accepted. The shared port can accept a refill during a mesh hold or once its side stops reading. A reset takes priority, discards both the active and incomplete panels, and restarts from the immutable matrices. The original tentative-output assumption still applies.

## Matched 2 KiB experiment

All rows use the [same synthetic 8 × 384 by 384 × 8 matrices](../examples/split_k.py) and 24,576 products. Each design searches every feasible constant depth up to 128, or 64 for ping-pong. The table reports the smallest winning depth in each column. Periodic masks are 101 for reads, 001 for writes and 1110 for mesh enable.

| Design | Always ready D | Clocks | Periodic D | Clocks |
| --- | ---: | ---: | ---: | ---: |
| Serial | 96 | 1,368 | 105 | 1,926 |
| Shared | 96 | 1,347 | 107 | 1,791 |
| In-place A first | 105 | 1,287 | 106 | 1,815 |
| In-place B first | 101 | 1,047 | 104 | 1,491 |
| Ping-pong | 56 | 1,086 | 56 | 1,518 |

**Hold depth fixed at 101.** Serial and in-place B first both transfer 6,400 bytes, reserve 1,872 bytes including partial sums and perform four passes. B first overlaps 321 reads with mesh advances, reducing modeled cycles by 23.46% from 1,368 to 1,047. The first B beat contains a complete row that is free after step 7. Consecutive B rows become available one step apart. Consecutive eight-byte groups along an A row typically need eight more steps. A first overlaps only 78 reads at this depth. Removing the separate write port cuts B-first overlap to 21.

**Hold depth fixed at 64.** Ping-pong overlaps 390 transfers compared with 350 in-place B first. But its two slots leave no room for 64 partial sums. Five boundaries each cost 512 extra bytes, or 320 clocks total. The 40 additional overlaps recover only part of that cost. Ping-pong finishes in 1,390 clocks versus 1,110. Retuning ping-pong to depth 56 keeps all sums local and reduces its cost to 1,086.

## Check the accounting

The [sweep](../examples/refill_study.py) checks 1,152 runs totaling 2,394,351 clocks. For this shape, all beats carry eight bytes. Start with 1,184 fixed clocks, add 46 per pass, add spill and reload bytes divided by eight, add idle clocks and subtract clocks that complete both a mesh step and a beat. The [viewer tests](../tests/refill.cjs) check all choices and the eleven replay clocks.

During overlapping passes the event format is `["P", base, t, side, offset, length, advance, status]`. Base is the current K offset. The next panel starts at base + D. The status records the first applicable condition in order.

- `done` means all bytes arrived and only mesh work remains.
- `live` means some destination byte still has a pending read.
- `port` means the current boundary read occupies the shared side.
- `wait` means the external read mask denies service.
- `take` means the next beat transfers.

The waits counter counts clocks with neither advance nor transfer, excluding reset. Stall reasons can coincide with productive work and must not be added directly to elapsed time.

These are simulated cycles for one output tile. The model assumes vector reads, packed transfers and combinational release checks. It does not model SRAM macro timing, bank conflicts within a vector, read response latency, physical area, power or clock frequency. A faster cycle count need not imply a faster circuit. RTL validation remains open.
