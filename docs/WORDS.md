# Should a five-byte read cross an eight-byte word?

[Back to ArrayScope](../README.md) · [Interactive timeline](../words.html) · [Synthetic input](../examples/word-vector.txt) · [All 255 schedules](../examples/words.csv)

A matrix accelerator receives a five-byte beat starting at offset 5. Three bytes fit in the current word. The last two belong to the next word. A single destination word address per clock forces a choice. Accept all five and save two, or shorten this request to three and start a fresh request at offset 8.

Open `words.html` locally. Choose **Clustered**, then **Alternating**. Both patterns let the memory serve four reads per eight clocks. **First split** jumps to the local write of A[8…9]. Step back one clock to see how the request sizes differ. The two timelines share a clock axis.

## The ranking reverses

The test multiplies an 8 × 16 signed INT8 matrix by a 16 × 1 vector on an 8 × 8 mesh. It reads 144 bytes and writes eight INT32 outputs. Only the read calendar and issue policy change. The leftmost bit is clock zero. A one allows an input handshake. Writes are always ready.

| Repeating mask | Buffered clocks | Aligned clocks | Buffered blocked reads | Aligned blocked reads |
|---|---:|---:|---:|---:|
| 11110000 | 112 | 98 | 39 | 32 |
| 01010101 | 90 | 102 | 17 | 36 |
| 11111111 | 73 | 66 | 0 | 0 |

Both policies need 23 compute clocks, no bank read stalls and seven store clocks. Each panel starts at byte zero. The buffered policy uses 26 + 4 input beats and 13 extra local writes. Its total is 73 plus blocked clocks. Aligned reads use two beats per eight-byte word (5 + 3), or 36 beats total. Their total is 66 plus blocked clocks.

With alternating availability, the buffered policy spends the 13 suffix clocks in closed slots. Its six fewer external reads save 12 clocks. During clustered service some suffix writes consume open slots and push the next request into a closed interval. Across every nonzero eight-bit pattern the aligned policy wins 122 times, buffering wins 91 times and 42 tie. Among just the 70 four-open patterns those counts are 39, 9 and 22. These counts weight bit patterns equally and make no traffic probability assumption.

## Implementation and cost

Enable `--split-words 1` in [bank mode](BANKING.md). External width W and prefix copy width must each be between 1 and the number F of banks per operand. The default mode still requires divisors of F.

* **Buffered** (`--align-reads 0`). A beat remains unchanged until accepted. Write the in-word bytes on acceptance. Reserve the full length in the destination, retain only the remaining bytes and write them on the next clock. Until then the unwritten positions are invalid. No new read or prefix copy may take that port. A demand suffix has phase `fragment` and must finish before computation. A direct prefetch suffix can overlap active compute, a frozen mesh or the first C store, even if that store is blocked.
* **Aligned** (`--align-reads 1`). Stop at each word boundary before offering the beat. The restriction applies even when an early offer initially targets staging, because slot release can redirect a held beat. The narrower request changes both prefetch admission and service timing.
* **Local copies** stop at a destination word boundary and resume from the next byte. Staging accepts whole beats. A and B use independent bank groups. C has its own local source and shares the external bus.

For buffered transfers, beat starts have residues that are multiples of gcd(W,F). The latest possible start is F − gcd(W,F), so the largest suffix is W − gcd(W,F) bytes. With W = 5 and F = 8 the bound is four bytes, attained at offset 15. The aligned policy needs no suffix payload. The vector case reserves 256 bytes for two padded slots, 16 lane bytes and no staging. The resulting input budgets are **276 B buffered** and **272 B aligned**. The model excludes metadata, control logic, output storage and PE registers.

The JSON `split` object reports policy, suffix capacity, observed peak, split beats, deferred bytes and demand suffix clocks (`loads`). A trace event's optional `fragment` records panel, target tile, offset and hex data for the local completion. Its parent still describes the external offer. A suffix must never be counted as a second accepted read. The `fill` field counts reservations, including accepted bytes waiting to be written.

## Reproduce

From an extracted project with C++17, Python 3 and Node.js, run

```sh
make all
for mask in 11110000 01010101; do
  for align in 0 1; do
    build/arrayscope --resume 1 --order snake --size 8 --bandwidth 5 \
      --banks 8 --split-words 1 --align-reads "$align" --copy-width 3 \
      --recycle 1 --copy-order idle --read-ready "$mask" < examples/word-vector.txt
  done
done
python3 -B examples/word_study.py --check
python3 -B -m unittest discover -s tests -p test_fragments.py -v
node tests/words.cjs
```

The [Python sweep](../examples/word_study.py) checks signed dot products, register states and physical bank writes. The [browser test](../tests/words.cjs) compares phase, panel, offset or step, and length at every simulated clock against the executable. The [protocol tests](../tests/test_fragments.py) also exercise 272 seeded configurations, including clipped panels and both policies for every 1 ≤ W ≤ F ≤ 16. In the two-tile regression, a B offer stalls at clock 43, transfers at 44 and writes its final byte alongside the first C beat at 45. Dropping, duplicating or corrupting that suffix must fail replay.

The interactive timeline models only this vector workload. [Registered bank responses](RESPONSES.md) cover a separate one-clock latency experiment. Wider-than-word transfers, arbitrary base alignment, multiple outstanding fragments and RTL timing remain unverified. Results are synthetic software simulations.
