# Observing every advance with a minimum set of product taps

[Try the layout](../tap-plan.html) · [C++ observer](../src/mesh_taps.hpp) · [Independent certificate](../examples/tap_plan.py) · [ArrayScope](../README.md)

On the fourth advance of a 3 × 3 outer product, the last input has arrived and the bottom-right cell has yet to multiply. The [two endpoint signals](PHASE_EVIDENCE.md) are both silent. One extra observation at row 2, column 1 catches this advance even when the product is zero.

Open the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open `tap-plan.html`. Remove the dot on the bottom row, select **First gap**, then restore the layout. Try the 16 × 16 preset and compare the two placement policies. The interactive diagram uses equations. The recording table comes from the C++ driver.

## Results and cost model

The input monitor and the selectable bottom-right counter are already available. An extra tap reports a change in the low bit of one cell's product count. The observer ORs all changes with the endpoints and records one activity bit per clock. Each cell takes at most one product per clock. A hold preserves every count. Every selected counter must be sampled even when a different tap fires.

| Policy on a 16 × 16 mesh | Distinct extra sources across all tiles | Peak extra sources selected together | Missed advances |
| --- | ---: | ---: | ---: |
| Input and corner only | 0 | 0 | 4,200 |
| Fixed pool, always sampled | 105 | 105 | 0 |
| Tile plan drawn from the same pool | 105 | 14 | 0 |

The [C++ sweep](../tests/phase_shapes.cpp) ran 32,768 shapes, with independent active dimensions from 1 to 16 and depth from 1 to 128. Zero operands keep all sums constant. Both new observers detected 2,605,056 advances and reported no pulse on the 2,605,056 inserted holds. The endpoint gaps affected 1,015 shapes. The tile plans select 2,339 extra positions in total when counting each shape once.

A simpler plan always takes the bottom cell on each chosen diagonal. Across all shapes that requires access to **196** distinct positions. Moving some taps one row up and one column right keeps every product window identical and reduces the union to **105**. Both plans require at most 14 simultaneous selections. These are logical source counts. The tile plan adds selection and depth tracking, and routing may outweigh the savings in sampled state. No cells were removed from the matrix multiplier.

## Reproduce the ambiguous recording

Use C++17, Make, Python 3.10+ and Node.js 18+. From the project root run the following commands.

```sh
make tap-plan-check
build/replay 3 --phase < examples/tap-early.txt > build/received.txt
build/replay 3 --planned < examples/tap-request.txt > build/on-time.txt
build/replay 3 --planned < examples/tap-early.txt > build/moved.txt
build/replay 3 --fixed < examples/tap-early.txt > build/fixed.txt
cmp build/fixed.txt build/moved.txt
```

Run each diagnostic separately. Both intentionally return exit code 1 for a discrepancy.

```sh
python3 -m verify.phase_evidence 3 examples/tap-request.txt build/received.txt build/on-time.txt --mode covered
python3 -m verify.phase_evidence 3 examples/tap-request.txt build/received.txt build/moved.txt --mode covered
```

| Seven local clocks including clear | Recording error | Timing change |
| --- | --- | --- |
| Actual phase | 0101101 | 0101001 |
| Received phase | 0101001 | 0101001 |
| Endpoint activity | 0111001 | 0111001 |
| Covered activity | 0111011 | 0111101 |
| Verdict at clock 4 | bit | shift |

The examples replay the two schedules from the depth-one stream experiment. Local clock 4 maps to stream clock 6 in that experiment. The first diagnosis uses the phase file from the early run because it is exactly the on-time recording with bit 4 flipped. Real diagnosis requires activity sampled from the run in question. Using the requested pins to fabricate that observation would bias the verdict.

Use `--mode covered` with `--planned` or `--fixed` activity. Keep the original `either` mode for `--activity`. The [Python decoder](../verify/phase_evidence.py) expects one pulse per advance in covered mode. A missing activity sample is written as `?` in its original slot. Removing either sample at 4 or 5 still permits diagnosis. Removing both returns `ambiguous`.

## Why the tile plan is minimal

Number advances from 1 and rows and columns from 0. At diagonal d = row + column, a cell consumes products on advances d + 1 through d + K. Let M = max(H,W). Inputs cover advances 1 through M + K − 1. The corner covers H + W − 1 through H + W + K − 2.

The uncovered length is **G = max(0, min(H,W) − K − 1)**. One additional cell covers at most K advances. Therefore at least **ceil(G / K)** taps are needed. Choose diagonals M + K − 1, M + 2K − 1 and so on, stopping before H + W − 2. Each starts at the first uncovered advance of its block. The last block may overlap the corner. This achieves the lower bound.

For H = 12, W = 8 and K = 3, advances 15 through 18 escape the endpoints. Diagonals 14 and 17 cover 15–17 and 18–20. A single tap cannot span all four missing advances.

The packed drive omits K. The planned observer counts valid west lane-zero tokens, ignoring all-empty holds. The first nonempty transfer without that lane reveals the depth on advance K + 1. Every tile needing an extra tap has this transfer before its first selected product at M + K. Thus initializing selected history to zero is safe. Reset clears the depth estimate and all history, including on interrupted tiles. Neither observer receives the requested enable.

## Why 105 fixed positions suffice and are necessary

Assume top-left active rectangles and one common enable. On diagonal d, list all cells with both coordinates positive by increasing row. Select the second, fourth and subsequent even-numbered entries in that list. Every adjacent pair contains a selected position.

For a silent advance s choose d = s − 1. The bottom active row intersects this diagonal at column d − H + 1, between 1 and W − 2. Its upper-right neighbor also lies in the active rectangle. These two adjacent entries include one fixed tap. That tap sees the first product on its diagonal at s. This is also how the tile plan stays inside the fixed pool.

For the lower bound take any adjacent pair (r,c) and (r+1,c−1), with c at least 2. Set H = r + 2, W = c + 1 and K = 1. At advance r + c + 1 the endpoints are silent and only these two cells multiply. At least one of them must be monitored. Pairing consecutive entries without reuse gives floor(L / 2) disjoint requirements on a diagonal of length L. Summing across the positive-coordinate 15 × 15 region gives 105. This lower bound applies to the union of selectable extra positions as well.

The Python certificate builds each silent advance's candidate set from product windows, checks coverage and packs disjoint requirements. It accepts a minimum only when the packing size equals the number of selected taps. It checks all 16 mesh sides for universal layouts and 32,768 individual plans at side 16. [Tests](../tests/test_mesh_taps.py) also enumerate small subsets, interrupt jobs, repeat resets and inject missing or invalid observations.

## Limits

These results assume legal dense wavefronts, aligned clocks, valid counters and the single-fault model of the [phase diagnostic](PHASE_EVIDENCE.md). An activity pulse cannot certify correct arithmetic. A shared failure, skipped product, independent cell stalls, lost clock or corrupt second channel can violate the model. All comparisons use synthetic software runs. RTL simulation, synthesis and physical measurements remain open.
