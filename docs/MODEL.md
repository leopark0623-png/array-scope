# Model contract

[Back to ArrayScope](../README.md)

## Input and output

The [CLI](../src/main.cpp) consumes whitespace-separated decimal integers from standard input. Give M, K, N in the range 1 through 128, then the M × K entries of A and the K × N entries of B in row-major order. Operands range from −128 through 127. Input and option errors exit with status 2. A completed simulation writes one JSON object to standard output.

| Flag | Default | Meaning |
| --- | --- | --- |
| `--size P` | 4 | Square mesh dimension, 1–16 |
| `--cache L` | 2 | Shared number of input panel slots, 2–128 |
| `--bandwidth W` | 8 | Transfer width in bytes per clock, 1–65,536 |
| `--order` | row | row, col or snake |
| `--path` | omitted | Comma-separated permutation of zero-based row-major output tile IDs. Mutually exclusive with an explicit order |
| `--stalls` | 0 | 1 inserts one clock immediately before each compute step numbered 2, 7, 12, … within every tile |
| `--trace` | 0 | 1 records all cycles. Requests over two million PE slots (cycles × P²) are rejected |

A fixed schedule visits rows first, columns first, or alternates left-to-right and right-to-left on successive tile rows. A custom path can describe any full permutation. For each origin (i,j), the tile height h and width w are clipped at the output edges. All tiles use the full K dimension.

## One multiply

Row r receives A[i+r,q] at step q+r. Column c receives B[q,j+c] at step q+c. After c horizontal and r vertical hops both meet at **step q+r+c**. Each PE holds its own signed 32-bit sum. The worst absolute bound is 128 × 128 × 128 = 2,097,152, safely within this representation. The last product arrives at step K+h+w−3, so a tile requires K+h+w−2 advancing clocks.

The mesh updates from bottom-right to top-left. Each destination reads its neighbors before those neighbors overwrite their registers. A global hold skips the entire update. The implementation checks matching operand indices, strict product order and exactly K products at retirement. A cell outside a partial tile does no work.

## Memory service

A tile needs row panel A[i:i+h,:] and column panel B[:,j:j+w]. Both lookups see the original, initially empty, shared cache. Reserve the pair together, evict least-recently used unrequested panels until it fits, then touch A followed by B. This prevents a missed A from evicting the B needed on the same tile. Each tag consumes one slot even when its panel is short.

Charge each missing panel separately at ceil(bytes / W). A costs hK bytes and B costs wK bytes. Write the output once at ceil(4hw / W) clocks. Unused transfer capacity is lost. Input traffic counts payload bytes only. No transfer overlaps another phase. Total clocks equal load + compute + stall + store. PE use is MKN / (P² × total clocks).

## Search objective

The planner memoizes the best suffix for a bitmask of remaining tiles and the ordered cache tags. These determine all possible future costs. For each next tile, add the two panel transfer delays to its best suffix. Compute and store costs depend only on the tile set. Deterministic holds also have a constant total across permutations. This permits the same plan to serve both hold settings.

The optimal path minimizes the tuple (load clocks, input bytes, tile sequence) lexicographically. Tracking only the set of resident tags loses eviction order. Counting only cache misses loses panel sizes. Optimizing only bytes loses per-transfer rounding. The search is exponential and capped at eight tiles. If all distinct tags fit, row order already achieves the compulsory traffic lower bound.

## Trace conventions

The JSON includes the configuration, input matrices, result C, statistics, tiles and an optional trace. Each tile reports its origin, extents, hits and half-open clock interval [begin,end). Phases are `loadA`, `loadB`, `mac`, `stall` and `store`. A frame identifies the zero-based cycle and tile position. Its step is −1 outside computation or holds.

The flat row-major cell array contains [q, a, b, sum after this product] for each active multiply. A null slot records no update. During a hold the viewer carries the previous sum forward. At the next tile boundary all sums start from zero. The example generator labels the planner's custom replay as `optimal` only after checking its path, timing and memory statistics against the analytical plan.
