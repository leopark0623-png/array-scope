# What can a correct product hide?

A reset cancels a pending read. Its bytes can still cross the link long after the replacement job starts. A scoreboard that checks only the final matrix will miss a corrupt cancelled response. This example tests the response itself, including every lane held under backpressure.

## Try the replay

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open [operands.html](../operands.html) locally. No server or installation is needed to view the example. The time axis uses zero-based edges. A run ending at edge 58 took 59 clocks.

1. Choose **13 · First split**. Both A rows need bank 1 in the plain layout. The second row's −18 waits for a separate read. The adaptive layout rotates that byte to bank 2.
2. Step from **18** to **19**. One layout can issue on edge 18 while the other spends a second beat sending its packet. The next adaptive issue lands inside the slow window.
3. Choose **20 · Reset**. Both slots contain job 1 data after job 2 starts. At edge 22 plain discards its obsolete packet. At edge 58 adaptive finally drops its packet and accepts a new request on the same edge. Its event log still contains job 1's bytes (5, 11, 4, −7) while the bank display already shows job 2.
4. Select result **C[0,0]** below the traces. Five products of −128 by −128 yield 81,920. Select **C[0,1]** to see cancellation to zero. The table shows mathematical partial sums in reduction order. They do not represent sampled hardware registers.

Bank placement is reconstructed from issue order and the [layout rule](SHAPE.md). The replay checks each packet's predicted lane values against its C++ return. The timeline shows queue contents after each edge. Raw events on that edge can include both an outgoing and an incoming packet.

## Run your own signed matrices

From the project root, use Make, C++17 and Python 3.10+. The Node test exercises the controls without a browser.

```sh
make build/watch
python3 -B examples/operand_replay.py examples/operands.json
python3 -B examples/operand_replay.py examples/operands.json --slow
python3 -B examples/operand_replay.py --slow --emit | build/watch
python3 -B examples/operand_replay.py --check
python3 -B -m unittest discover -s tests -p test_operands.py -v
node tests/operands.cjs
python3 -B examples/signed_sweep.py
```

Make a copy of [operands.json](../examples/operands.json). Supply three pairs in order, each written as `[A, B]` with each matrix represented by a list of rows. Job 0 starts at power-up, then the two resets start jobs 1 and 2. All three must use the same M × K and K × N dimensions. M and N range from 1 to 6 and K from 2 to 32. Use integers from −128 to 127. The reader rejects fractions, booleans, ragged rows, missing jobs and incompatible dimensions.

Use the default mode for any supported shape. For a 2 × 5 by 5 × 2 workload you can also export a standalone copy of the slow-window comparison. This command embeds all input values in the output, so use only shareable examples for a public replay.

```sh
python3 -B examples/operand_replay.py examples/operands.json --html > build/my-replay.html
```

The [C++ probe](../tests/watch.cpp) accepts one line per case. Append `data` after `shape M K N S`, then exactly 3K(M + N) whitespace-separated decimal integers. Write A followed by B in row-major order for each job. Negative values use a leading minus. All three blocks are checked before any events for that line. Omitting the entire data suffix preserves the [generated input](SHAPE.md). The Python driver's `--emit` option prints both verified lines for direct replay.

## Results for the bundled input

| Configuration | Plain clocks | Adaptive clocks | Final product in row order |
|---|---:|---:|---|
| Two entries, 4 B/clock, resets 0 and 1 | 28 | 23 | 81920, 0, 0, 32512 |
| One entry, 2 B/clock, resets 4 and 20, slow window, periodic stalls | 59 | 83 | 81920, 0, 0, 32512 |

The two profiles change several timing parameters. Compare layouts within each row. Neither layout skips zeros. The [clock breakdown](SHAPE.md) explains the reversal.

The [signed sweep](../examples/signed_sweep.py) partitions each signed byte domain into 43 groups of at most six values. One group forms rows and another forms columns. One reduction position carries the pair and the other four positions are zero. The active position rotates between cases. In 3,698 captures, **all 65,536 ordered byte pairs** are checked once per layout against direct scalar multiplication. The Python model also compares bus events and a separate outer-product calculation checks the output. This isolates signed products. It does not exhaust multi-term sums, arbitrary reset schedules or physical implementations.

The [fault tests](../tests/test_operands.py) flip one bit in cancelled and duplicate replies without changing the published product. The cycle checker rejects each modified trace. They also check the length-32 bounds −520,192 and 524,288 while the late reset boundary is covered by the [shape tests](../tests/test_shape.py). RTL simulation, synthesis and board measurements remain open.
