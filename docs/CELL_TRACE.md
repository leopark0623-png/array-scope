# Did the matrix fail, or did the recorder lose a word?

A descriptor tells the reader which matrix shape and panel depth were installed. It carries no dot products. A correct descriptor can accompany a broken multiplier, and losing a diagnostic record does not by itself change a published result.

![A single wrong entry in a 3 by 2 matrix and a separate missing descriptor offer](../examples/cell_trace.svg)

## Replay the counterexample

Open [Output replay](../trace-reader.html#cell) locally after extracting the ZIP. Choose **Both faults**, a two-word ring and **C[1,1]**. The other five cells are controls.

1. At full rate, choose **First difference**. Clock 89 shows the first incorrect panel sum. The matrix is still pending.
2. Choose **Publication**. At 107, only C[1,1] is wrong. Advance to 113 to see a second problem, a missing descriptor offer.
3. Switch to **Paced** and choose **First difference** again. The missing offer at 113 now comes first. The arithmetic fault appears at 115. The matrix publishes at 154.
4. Select **None** in paced mode and stop at 118. The diagnostic record is complete while the matrix is pending. Select **Lost record** and advance to the end. The matrix is still correct.

With Make, C++17, Python 3.10+ and Node.js 18+, run from the project root.

```sh
make cell-check
python3 -B examples/cell_trace.py --ring 2 --cell 3 --fault both --through 89
python3 -B examples/cell_trace.py --ring 2 --cell 3 --fault both --paced --through 113
python3 -B examples/cell_trace.py --ring 2 --cell 3 --fault lane
python3 -B examples/cell_trace.py --ring 8 --cell 3 --fault gap
```

Cell indices 0 through 5 are row-major. The time cutoff is an inclusive zero-based wall clock. Omit it to run to the end. The CLI reports the selected path and a verdict for the entire matrix. Each event lists wall clock, action, K index or panel base, two input operands, expected value and observed value. Publication uses the full inner dimension as its index. Non-MAC actions have null operands.

## Why a single byte moves the result by 768

The final job multiplies a 3 × 7 matrix by a 7 × 2 matrix. Its three panels have depths 3, 3 and 1. Processing elements (PEs) clear their local accumulators at panel boundaries. A merge adds the panel result to the earlier partial dot product.

| K range | Signed products for C[1,1] | Correct panel | Faulty panel | Correct merged | Faulty merged |
|---|---|---:|---:|---:|---:|
| 0–2 | −2, 14, −35 | −23 | −23 | −23 | −23 |
| 3–5 | −16, −18, −24 | −58 | 710 | −81 | 687 |
| 6 | 0 | 0 | 0 | −81 | 687 |

The [temporary build](../examples/cell_trace.py) treats the second west operand of each panel at PE (1,1) as unsigned. The first panel's byte is positive. At absolute K=4, the second panel interprets −6 as 250. Multiplication by 3 adds an error of 256 × 3. The running panel sum becomes 734 instead of −34. Clearing the PE for the final panel restores its local sum to zero while the merged result retains the error. Staging does not publish the matrix until the V handshake.

## Two clocks and two independent verdicts

The [C++ probe](../src/split_k.cpp) samples accepted mesh updates in a serial panel build. It records local clock, flattened cell, K index, incoming bytes and the post-add sum. It is limited to 100,000 updates. The sweep compares all other fields of the clean run against the ordinary coupled executable. Seven early jobs are replaced after installation, leaving eight diagnostic records and one published matrix.

The [Python checker](../verify/cell_trace.py) maps enabled local clocks onto the [coupled trace](COUPLED.md). For each cell and K it checks the accepted step at row + column + within-panel offset, the original input values and a direct signed prefix sum. It separately compares merge and staging payloads with the Python split-K schedule and the published element with a full dot product. A missing, duplicate or misaligned PE sample is a malformed trace. An incorrect intermediate value can be reported even if the final matrix agrees.

An [independent predictor](../examples/sink_trigger.py) generates the expected bytes from the workload and service calendars. Reader resets occur at 75 and 88. The final descriptor bytes are E3 00 88 81 in delivery order. The first offer at 113 is held, then accepted at 114. The last byte is accepted at 118. The recording fault replaces the final record's offers with idle in a separate observation after simulation. All underlying handshakes remain unchanged. Cutting a capture before an expected offer leaves the descriptor pending. Recording idle when a valid byte is due is a mismatch.

| Ring words | Compute | First wrong PE sum | Matrix publication | First missing offer | Last clean acceptance |
|---:|---|---:|---:|---:|---:|
| 2 | Full rate | 89 | 107 | 113 | 118 |
| 8 | Full rate | 73 | 91 | 113 | 118 |
| 2 | Paced | 115 | 154 | 113 | 118 |
| 8 | Paced | 99 | 138 | 113 | 118 |

Each timing profile runs clean, arithmetic only, recording only and both. A two-word ring adds 16 hold clocks here. Paced mode uses periodic enable mask `0001` and stage write mask `001` on the local clock. These changes move the computation relative to the reader. The order in which two failures become visible cannot establish which one caused the other.

The [tests](../tests/test_cell_trace.py) include an odd output count, shortened final panels, a single product and 128 products of −128 × −128. The [viewer test](../tests/cell_trace.cjs) checks all six outputs and every cutoff for each profile and fault selection. The browser panel replays stored cases. This experiment covers one resident split-K workload and two specific injections. It cannot identify the physical origin of arbitrary missing bytes. The results are software simulations without RTL or device measurements.
