# Where should seven bytes go?

[ArrayScope](../README.md) · [Interactive comparison](../storage.html) · [Pareto search](../storage.py) · [Frontier data](../examples/storage.csv)

A cache keeps panels for reuse. A staging buffer can overlap the next load with the current multiply. Both consume memory. Which should get the next byte?

## A change of winner at fixed capacity

Open the comparison from the extracted ZIP. Select **No waits**, **First tie**, then **Reversal**. Both designs multiply a synthetic 3 × 1 column by a 1 × 3 row on a 2 × 2 mesh. A single shared port moves one byte per clock. Reads may stall for up to two clocks each. Writes never stall. Each design chooses an order before it sees any delays.

| Design | Cache + stage | Best order at 12 waits | Input bytes | No waits | Worst at 9 | Worst at 12 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| [A](../examples/split-2.txt) | 4 B + 3 B | 1,0,2,3 | 7 | 47 | 56 | 58 |
| [B](../examples/split-3.txt) | 6 B + 1 B | 0,1,2,3 | 6 | 48 | 56 | 57 |

A wins up to eight waits. They tie from nine to eleven. At twelve, B wins. A retains two panels and reloads the short final column. B retains three panels and fetches every input just once. A can overlap more initial work, but its extra read gives the memory system another opportunity to stall.

A single script out of 2,179 admissible scripts for A misses the 57-clock deadline at budget twelve. Its waits in read order are **2 2 2 2 2 0 2**. Only one of the twelve overlaps computation, giving 47 + 12 − 1 = 58. B's all-twos script hides three, giving 48 + 12 − 3 = 57. All 729 scripts for B meet the deadline. The script spaces have different dimensions. Counts do not estimate field reliability.

### Replay the witnesses

Run from the project root with the [standard tools](../README.md#reproduce-the-experiment).

```sh
make check
./build/arrayscope --resume 1 --delays 1 --size 2 --bandwidth 1 --cache 2 --stage 3 --path 1,0,2,3 < examples/split-2.txt
./build/arrayscope --resume 1 --delays 1 --size 2 --bandwidth 1 --cache 3 --stage 1 --path 0,1,2,3 < examples/split-3.txt
python3 storage.py 3 1 3 --size 2 --bandwidth 1 --capacity 7 --read-limit 2 --write-limit 0 --budget 12
```

The two replays return the same matrix. The optimizer also considers **unused space**. At 12 waits, reducing A's stage from three bytes to one retains its 58-clock bound. This five-byte configuration dominates A in allocated storage. B is the smallest design meeting the 57-clock target.

## Allocation and occupancy

The storage search tracks tags and panel sizes. The [resumable C++ replay](CACHE.md) retains the signed bytes and checks occupancy against those predictions. The analysis charges each interchangeable slot the size of the largest input panel in this job. With INT8 inputs and tile edge D, that is K × min(D, max(M,N)) bytes. A partial edge panel reserves the same slot but contributes only its actual payload to the peak valid cache bytes. Tags distinguish A row panels from B column panels. A pair is reserved atomically, with both hits protected before eviction.

In B, three 2-byte slots reserve six bytes. At most five valid bytes reside in those slots along the chosen route. The one staging byte is separate. The demo reports peak staging for the displayed witness. Cache and stage peaks need not coincide. These are logical input payload estimates. They exclude tags, packing overhead, physical SRAM granularity, accumulators, outputs, wires and controller state.

## Search and independent checks

A point is dominated if another candidate uses no more allocated bytes, read traffic or worst-case clocks and strictly improves at least one. The solver retains all distinct nondominated triples. For identical triples it favors lower zero-wait time, then fewer slots, smaller stage and lexicographic path. It examines all tile orders including slower low-traffic ones. Taking only the fastest order per allocation could lose valid tradeoffs.

Extra slots beyond the distinct panel count cannot prevent another miss. For each slot count, only [whole-beat admission thresholds](MINIMAX.md#how-small-can-the-buffer-be) can change latency. Every intermediate size is dominated by its preceding threshold. The search processes equal-size candidates together and then sweeps by increasing read traffic. A candidate survives only if its latency beats every previous point with no more traffic. The returned JSON includes a concrete wait vector for every survivor.

The [compiled sweep](../examples/storage_study.py) uses [C++ enumeration](../tests/waits.cpp) to check 1,315,116 executions across both splits and all 24 orders per split. It bins actual elapsed clocks by total wait count and checks each maximum against the fixed-order solver. Each C++ execution checks matrix values against direct multiplication. A [second test](../tests/test_storage.py) checks complete frontiers with both read and write stalls and tests short panel tails, rejected inputs and a byte-by-byte search. The [viewer checks](../tests/storage.cjs) cover 225 budget/deadline pairs.

The exact frontier supports up to six tiles, 100,000 order/configuration candidates, 4,096 stage bytes, 4,096 total blocked clocks and 0–63 waits per beat. Limit the search with `--max-cache` or `--max-stage` for large jobs. The contract uses ordinal waits, static orders and no reset or periodic mask. Runtime grows factorially with tile count.

## Six tiles with the same 84-byte budget

Use the [5 × 7 by 7 × 10 example](../examples/5x7x10.txt) with a 4 × 4 mesh, 8-byte port, up to two waits per read and one per write. Each worst-case witness spends all 56 allowed waits.

| Allocation | Order | Read bytes | Baseline | Hidden waits | Worst clocks |
| --- | --- | ---: | ---: | ---: | ---: |
| 3 slots, no stage | 0,3,1,2,4,5 | 112 | 106 | 0 | 162 |
| 2 slots, 28 B stage | 5,3,0,2,1,4 | 126 | 93 | 18 | 131 |

Trading a slot for staging costs 14 more read bytes but saves 31 clocks under this contract. Thirteen clocks come from the baseline difference and eighteen from hidden waits. Both alternatives remain on the frontier. Both write the same 200 output bytes.

```sh
python3 storage.py 5 7 10 --size 4 --bandwidth 8 --capacity 84 --read-limit 2 --write-limit 1 --budget 56
python3 examples/audit_storage.py --all
```

The [audit](../examples/audit_storage.py) replays one worst-case witness for each of 720 orders at each of 30 byte allocations and compares the complete frontier with the threshold search. Omit `--all` to replay only the reported frontier. The full run starts a separate process per witness and may take several minutes. The larger study checks 21,600 witnesses. It does not enumerate every possible delay vector or establish physical chip timing.
