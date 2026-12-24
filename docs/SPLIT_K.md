# A fourth pass can save 82 clocks

[ArrayScope](../README.md) · [Job replacement](JOB_SWITCH.md) · [Interactive comparison](../split-k.html) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

An 8 × 384 by 384 × 8 INT8 multiply needs 24,576 products. The [22-bit mesh](ACCUMULATOR.md) can accumulate at most 128 terms at once. With 2,048 bytes of shared scratch memory, using the full depth leaves no space for the running totals. **Four 96-term passes finish in 1,368 modeled clocks. Three 128-term passes take 1,450.**

## Try it

Extract the ZIP and open [split-k.html](../split-k.html) offline. Compare **Fastest** and **Widest**. Increase scratch to 2,304 bytes and repeat. The 128-term panels and all 64 INT32 partial sums now fit together. Select **Periodic stalls** to see how the starting phase of each transfer changes the optimum.

From the project root, use Make, a C++17 compiler, Python 3.10+ and Node.js 18+.

```sh
make split-check
python3 -B -m unittest discover -s tests -p test_split_k.py -v
echo '1 2 1 1 2 1 01 1 -1 1 -128 127 -128 -128' | ./build/split-k
```

The last command computes (−128 × −128) + (127 × −128) = 128. With only two bytes of scratch, the first sum has to leave the tile. The write offers 16,384 at clock 4, holds until clock 5, then a later read restores it. The job takes 12 clocks. Change the reset field from −1 to 5 to cancel that transfer and restart.

## Account for the difference

The [C++ experiment](../src/split_k.cpp) uses one fixed panel depth D, except for the final remainder. The operand reservation is 16D bytes on this tile. Every unretained partial sum requires a four-byte write and a four-byte read at each boundary.

| Always ready, 2,048 B | D = 128 | D = 96 |
| --- | ---: | ---: |
| Operand reservation | 2,048 B | 1,536 B |
| Local sums | 0 | 64 |
| Operand traffic | 6,144 B | 6,144 B |
| Intermediate traffic | 1,024 B | 0 B |
| Final output | 256 B | 256 B |
| Fixed clocks | 1,184 | 1,184 |
| Pass overhead | 138 | 184 |
| Intermediate transfer clocks | 128 | 0 |
| Total clocks | 1,450 | 1,368 |

Fixed work consists of 768 input beats, 384 mesh steps and 32 output beats. Each pass adds 14 steps for the last row and column and 32 cycles to merge 64 outputs through two lanes. Adding a pass costs 46 clocks and saves 128 transfer clocks. This explains the 82-clock difference without consulting the trace.

Three passes require exactly 128 terms each. Four or more need at least 1,184 + 4 × 46 clocks. Depths 96 through 112 reach that lower bound with zero spills. This argument assumes serialized work and always-ready service.

| Scratch in bytes | Always ready, fastest D | Clocks | Periodic stalls, fastest D | Clocks |
| ---: | --- | ---: | --- | ---: |
| 1,792 | 96 | 1,368 | 96 | 1,929 |
| 2,048 | 96–112 | 1,368 | 105, 106 | 1,926 |
| 2,304 | 128 | 1,322 | 128 | 1,878 |

The periodic case uses read, write and mesh masks 101, 001 and 1110. At 2,048 bytes, D = 96 and D = 105 both transfer 6,400 bytes. The former waits 561 clocks and the latter waits 558. Equal traffic does not determine latency.

## Reuse the executable

Supply whitespace-separated fields followed by signed INT8 A and B in row-major order.

```text
M K N D scratch_bytes read_mask write_mask mesh_mask reset_clock trace
```

- M and N are 1–16. K is 1–4096. D is 1–min(K,128). Each pass starts with a cleared mesh and uses the existing cached-panel interface. The original simulator's K limit is unchanged. At K = 4096 the magnitude of any prefix is at most 67,108,864, safely inside INT32.
- Scratch is between D(M+N) and 65,536 bytes. Two packed input panels reserve D(M+N) bytes throughout. Retain the longest row-major prefix of complete output pairs that fits, including a single final word for odd tiles if it fits. One pass needs no retained sums. The PE grid, two merge registers, control and external buffers are outside the budget.
- The bus serves one packed read or write of up to eight bytes per clock. Panels start on separate beats. Masks are 1–32 binary digits with at least one 1. They repeat from absolute clock zero. A blocked request holds its position. Mesh holds freeze the grid. Each pair takes one unblocked merge clock, including first-pass initialization. A spill reload precedes its merge. The final pass writes each merged pair directly to the result.
- Use −1 for no reset, a clock from 0 through 100000000 or a [strictly increasing comma-separated list](RESET_TRAIN.md) of up to 256 such clocks. Each reset wins over acceptance and consumes a clock. Replay waits for any required drain. Accepted bytes still count. Writes go to tentative storage and only the completed attempt is returned. The first pass initializes every sum before reuse. A reset after completion has no effect.
- The JSON includes flat row-major c, cycles, waits, resets, reserved scratch, kept words and accepted bytes by operation. Use trace 0 for summaries on large jobs. Trace 1 adds a row per clock in the form `[op, K offset, position, amount, accepted, x, y]`. A/B use byte offsets and bytes, T uses the local mesh step with zero amount, M uses first output index and lanes, R/W/C use first output index and bytes. R reads a spill, W writes one and C stages final output. M/R/W/C carry signed sum pairs with zero padding. X marks a reset. A/B/T do not expose data values.

## Evidence and limits

The [generator](../examples/split_k.py) runs all 736 feasible depth and service combinations. The [Python reference](../verify/split_k.py) computes exact prefix dots directly from the two matrices and looks up the next grant by phase. It checks the command, position, grant and exposed payload at each of 1,690,548 clocks, plus counters and final outputs. The [tests](../tests/test_split_k.py) also cover a reset at every clock of a small job, odd spill tails, extreme products through K = 4096, a corrupted reload and invalid inputs. [Control tests](../tests/split_k.cjs) replay every depth in the chart.

This is a single-tile C++ experiment with synthetic inputs. It assumes sufficient local ports and no overlap, cache reuse, address penalties or response latency. Reset discards tentative external writes by contract. The model does not implement a physical rollback protocol. The sweep covers fixed depths only. It measures neither hardware timing nor energy.
