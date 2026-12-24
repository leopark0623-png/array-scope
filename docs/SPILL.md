# A write survives reset

[ArrayScope](../README.md) · [Replay the two experiments](../spill.html) · [Download project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

When a tile cannot keep all its partial sums on chip, consecutive passes reuse the same external addresses. A reset clears the controller but an accepted write may still reach memory. Can the next attempt start before that write completes?

## A dot product that counts one term twice

Extract the ZIP and open `spill.html` in a browser. Select clocks 18, 20 and 24. Rebuild with Make, C++17, Python 3 and Node.js from the project root.

```sh
make spill-check
python3 -B -m unittest discover -s tests -p 'test_spill_port.py'
echo '1 3 1 1 2 1 1 1 13 1 2 3 4 5 7 11' | ./build/split-k --spill fence 1,1,8,1,1,1,1 1
```

This synthetic 1 × 3 by 3 × 1 multiply has two scratch bytes, just enough for the current A and B elements. The three running sums should be 10, 31 and 75. The write of 31 leaves at clock 12. Reset wins at clock 13. The write still lands at 20.

| Policy | First new store request | New 10 visible | First reload response after reset | Total clocks | Output |
|---|---:|---:|---|---:|---:|
| Drain before replay | 25 | 26 | 10 at 31 | 42 | 75 |
| Fence at spill access | 21 | 22 | 10 at 27 | 38 | 75 |
| Fault injection | 18 | 19 | 31 at 24 | 35 | 96 |

The [experiment](../examples/spill_study.py) removes just the access fence in a temporary C++ build. The first trace disagreement is at clock 18. At 20 all three memories hold 31, yet only the faulty run has already committed the new 10. That run later adds 21 to 31, then adds 44, giving 96. Checking only the RAM snapshot at clock 20 misses the error. The fault build deliberately allows an old store and a fresh request to coexist and is never a selectable production mode.

## Why a fence suffices here

The [spill port](../src/spill_port.hpp) admits one outstanding transfer. A cancelled read response can be discarded. A cancelled write still commits its captured value on acknowledgement. The two safe policies both prevent fresh access through that port until the next edge after retirement.

The first pass initializes every spilled pair from a cleared mesh and never reads its former value. Its writes finish before the next pass can reload. This establishes the correct prefix after restart. Every later pass reloads that prefix and adds its own disjoint set of terms. This argument requires exclusive ownership of the spill addresses and immutable inputs that do not alias them. Fencing lets independent panel loads, mesh steps and local merges run during retirement. It requires the response logic to keep running while those units advance.

### Port and trace contract

Append `--spill drain|fence delays ready` after any [split-K](SPLIT_K.md#reuse-the-executable) and [panel queue](PANEL_QUEUE.md) options. Without it, spill reads and writes retain their original immediate semantics.

- Read and write grants still use the input masks. The delay sequence contains 1–32 comma-separated integers from 1 to 64. Index it by accepted spill requests, counting both reads and writes from zero across reset. Response readiness repeats from absolute clock zero using 1–32 binary digits with at least one 1.
- At grant t a store captures its payload and a load snapshots its pair. Retirement occurs at the first ready edge at or after t + delay, excluding the reset edge. The response path is independent of panel traffic. The [reset schedule](RESET_TRAIN.md) also supports further resets while a fence is active. Only tentative final output is discarded on restart, along with local controller and compute state. External spill memory persists.
- W and R count bytes on request acceptance, including cancelled work. W carries data and R carries zeros. S represents a response cycle. The accepted S for a read carries the signed pair. F blocks progress until an abandoned response retires. For S and F the accepted bit marks completion. The final JSON field `stale_completion` records the most recent abandoned response clock even during another operation, or −1 if none. Idle S and F clocks count as waits.
- The [Python reference](../verify/split_k.py) derives response clocks from grant calendars and computes prefix dots from scratch. It never inspects the C++ memory. [Tests](../tests/test_spill_port.py) cover a reset that coincides with acceptance, odd tails, a discarded read, completion during panel traffic, invalid parameters and summary parity.

## Move reset through an entire job

The second experiment uses a 3 × 7 by 7 × 3 tile, depth 3 and 58 scratch bytes. Panels take 18 bytes and three operand queue slots take 24. Four local INT32 words use the last 16 bytes. The other five words spill in three beats per boundary. The driver fixes both matrices and runs shared panel ports, masks 101 / 10 / 001 for read / write / mesh, panel delays 4,1,2 with readiness 01 and spill delays 13,2,31,1 with readiness 101.

For each of the 249 clocks of the uninterrupted trace, inject one reset and compare both policies. The 498 replays cover **191,414 clocks**. Each matches the reference at every edge, preserves its pre-reset prefix and returns the same matrix. Each pair transfers identical byte counts. Fencing finishes earlier in 115 cases and ties in 134. At reset 57 the old response retires at 87. Fencing finishes in **315 clocks** versus **345** with drain. The [offline chart](../spill.html) exposes every pair and the [control test](../tests/spill.cjs) checks all 249 selections.

These are model cycles for two synthetic cases. The sweep does not establish a universal performance ordering. It assumes reliable responses, an independent completion path, one tile, one reset and blocking spill accesses. It excludes persistent output stores, cache coherence, physical timing and area. No RTL or device measurement is implied.
