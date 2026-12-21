# What happens when panel copies take time?

[ArrayScope](../README.md) · [Offline slot timeline](../recycle.html#copy) · [60 schedules](../examples/copy.csv)

A faster local copy can make a matrix multiplication **two clocks slower**. On the small job below, widening the copy path from one to two bytes per clock frees the input slot one edge earlier. The controller uses that edge to issue a read. Memory stalls, and the pending read delays the first store.

## Replay the reversal

Download the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open `recycle.html`. Select **Compare explicit copies**, then **Held read**. Inspect **Copy first** at clock 31 and toggle the copy rate between 1 and 2 B/clock. Clock numbers start at zero.

| Clock | 1 B/clock | 2 B/clock |
| ---: | --- | --- |
| 30 | Copy 02 to B[0] | Copy 02 00 to B[0..1] |
| 31 | Copy 00 to B[1] | Offer 03 80 at B[2..3]. Memory is busy. |
| 32 | Start storing C | Hold the same offer |
| 33 | Hold a store | Accept 03 80 |
| 34 | Continue stores | Start storing C |

The two signed bytes in the held beat are 3 and −128. The fast copier saves one demand clock, adds two drain clocks and encounters one extra store wait. Total latency changes from **110 to 112 clocks**. Both schedules read 36 B, write 72 B and compute the same signed matrix.

Run this synthetic 3 × 4 by 4 × 6 job from the project root with Python 3 and a C++17 compiler.

```sh
make all
for rate in 1 2; do
  build/arrayscope --resume 1 --order snake --cache 2 --size 3 --stage 2 \
    --bandwidth 2 --read-ready 000111 --write-ready 0110101 --recycle 1 \
    --copy-width "$rate" --copy-order first < examples/copy-tail.txt
done
```

Add `--trace 1` to see individual moves. A held offer keeps its panel, data and offset. The controller cannot withdraw it when stores become eligible.

## Give each slot one writer

The original [last-use experiment](RECYCLE.md) swaps logical addresses at zero cost. With `--copy-width N`, A and B each occupy a fixed contiguous slot of P × K bytes. An additional S-byte stage holds a prefix of the one panel missing at the next snake tile. Only valid bytes count as live. Output storage and the mesh registers are separate.

1. Before release, an accepted prefetch goes into the stage. After release, it goes directly to its final panel offset, even if the request was first presented earlier. The destination is local to the controller.
2. At most one writer can update the released slot per clock. A valid read reserves the slot even when blocked. A local copy transfers up to N consecutive staged bytes per clock. Incoming suffix bytes can arrive before the prefix is copied. The next tile cannot consume a hole.
3. During stores, the separate output path reads C. Each store clock allows one local copy, even when the external write is stalled. Any remaining bytes require explicit `copy` clocks after stores. Both ready calendars continue advancing.
4. At the next tile, the demand path fills the remaining suffix. No copy traffic appears in the external read or write byte counts.

| Policy | CLI with copy width set | After the last input and before stores |
| --- | --- | --- |
| Fixed stage | `--recycle 0` | Keep the old panel through compute. Copy during stores. |
| Copy first | `--recycle 1 --copy-order first` | Finish outstanding reads, then copy before issuing another prefetch. |
| Wait for stores | `--recycle 1 --copy-order defer` | Spend the remaining compute window on new reads. |
| Use idle slots | `--recycle 1 --copy-order idle` | Prioritize reads. Copy on free compute or hold clocks when no offer owns the slot. |

JSON `copy` reports width, order, bytes copied, active copy clocks, exposed copy-only clocks and direct prefetch bytes. Each trace event carrying a copy includes its byte offset and hex data. The destination is the next tile's missing operand. The trace's `fill` counts all accepted prefetch bytes, even when the prefix still awaits copying. Local moves do not increase it.

## Why scheduling matters

| Synthetic job | Copy rate | Fixed | First | Defer | Idle |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long store | 2 B/clock | 2,044 | 2,044 | 1,984 | 1,984 |
| Long store | 4 B/clock | 2,044 | 2,025 | 1,984 | 1,984 |
| Short store | 1 B/clock | 34 | 32 | 33 | 32 |
| Held read | 1 B/clock | 110 | 110 | 112 | 112 |
| Held read | 2 B/clock | 110 | 112 | 112 | 112 |

**Long store.** The [24 × 16 by 16 × 24 job](../examples/scale-24x16x24.txt) uses an 8 × 8 mesh, a 20 B stage, two 128 B slots and two-byte external beats. Read slots 1 and 56 and write slots 16 and 19 close every 62 clocks. Copying 20 B at 2 B/clock takes ten clocks. Only seven compute clocks remain after the final input. Copy first spends all seven on local work. Deferring the same 160 B of copies across eight transitions lets 110 B arrive directly. All 80 copy clocks fit inside stores. The 60-clock advantage therefore survives explicit copying under this port design.

**Short store.** Use the [small job](../examples/copy-tail.txt) with an 8 B stage, eight-byte external beats and always-ready memory. A 36 B output tile takes five store clocks. Copying eight bytes at 1 B/clock leaves three exposed clocks if every copy waits for stores. The idle policy accepts four bytes at clock 10, copies one at 11 and leaves two exposed clocks. Copy first leaves only one exposed clock but needs an extra demand read. Both finish in 32.

## Check the evidence

```sh
python3 -B examples/recycle_study.py --check
python3 -B -m unittest discover -s tests -p test_copy.py -v
node tests/recycle.cjs
```

The [service calendar](../tests/test_stream.py) schedules complete request intervals independently of C++ and overlays local moves. [Byte replay](../verify/recycle.py) invalidates the old bank, applies recorded writes to a fixed pool and checks every valid input lane. [Regression tests](../tests/test_copy.py) change copy data and offsets, inject a second writer and drop the last move. They also compare each PE against partial dot products and test clipped panels, holds and short beats.

These are simulated clocks. The model grants a dedicated stage read path and an independent C source during stores. It assumes one-cycle group writes at arbitrary offsets, with byte enables and no bank conflicts within a group. The configured width gives a bandwidth requirement. Physical port count, area, clock frequency and power remain unmeasured. No hardware timing or RTL equivalence follows from this experiment.
