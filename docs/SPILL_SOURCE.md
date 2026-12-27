# When does waiting finish sooner?

A matrix job can leave partial sums in flight when it is cancelled.
Starting the next job early hides some of that latency. It can also change
which sums are still available locally when the next panel needs them.

![Six delay pairs favor waiting for the old writes](../examples/spill_source.svg)

## Replay the comparison

Extract the project ZIP and open [the spill comparison](../trace-reader.html#spillSource).
Choose **Drain wins**, then **Overlap wins**. The horizontal axis changes
the cancelled job's write delay. The vertical axis changes the new job's
write delay. Each square represents two C++ runs with matching inputs.

With Python 3.10+, a C++17 compiler, Make and Node.js 18+, run from the project root.

```sh
make spill-source-check
python3 -B examples/spill_source.py --case 6 4
python3 -B examples/spill_source.py --case 60 12
make reshape-check
```

The case command prints each accepted reload, the source tags sampled at that
edge and the response history. Clock indices start at zero. Total clocks
include the publication edge. The sweep regenerates and compares the saved data.
To refresh it intentionally, run `python3 -B examples/spill_source.py --write`
and then `node tests/spill_source.cjs --write`.

## Equal resources, different completion times

The [synthetic workload](../examples/spill_source.py) multiplies 1 × 3 by
3 × 3, then 2 × 3 by 3 × 2. Both jobs have three panels of depth one.
The first job issues a pair at edge 14 and a single word at 16. Reset at 17
leaves both writes outstanding. The replacement widens the last write from
one word to two at the same address.

Both policies use three 8-byte request slots and 4 bytes of operand storage.
The 16-byte output staging area is separate. A retained word pair uses a
free slot. Both policies fence a conflicting address until the old store
retires. Drain also waits for all old requests before descriptor setup.
Overlap can fetch the descriptor while those requests remain pending.

The shared return path accepts replies on phases 0 and 2 of a six-clock
period (`101000`). Descriptor tags use the same (2, 4, 1) configuration
for both runs. The replacement's memory read delay is three clocks before
arbitration. Matrix inputs, mesh steps, output writes and publication are
always ready. Write delays are relative to issue and fixed per job.
They do not shift to another request when forwarding eliminates a read.

| Old / new delay | Policy | Install edge | Reload path | Wait clocks | Total clocks |
| --- | --- | ---: | --- | ---: | ---: |
| 6 / 4 | Overlap | 31 | KRKR | 22 | 76 |
| 6 / 4 | Drain | 33 | KKKK | 14 | 66 |
| 60 / 12 | Overlap | 25 | YYYY | 58 | 110 |
| 60 / 12 | Drain | 87 | YYYY | 76 | 128 |

Each pass reloads words 0–1 then 2–3. **K** consumes a retained pair.
**R** requests external memory. **Y** forwards a pending write.
All four rows publish the same row-major output `[90, -37, 6, -23]`.

At delays 6 / 4, the second pair retires at 44 with the first pair still
occupying the retained slot. Equal widths leave the first pair in place.
Overlap consumes it at 46, then issues an external read at 49. That response
arrives at 56. The next pass also needs an external read, at 67.

Drain consumes the first pair at 48 **before** the second pair retires on
that same edge. This frees the slot in time to retain the second pair.
The next pass also hits. The two extra requests and eight additional wait
clocks account for the ten-clock difference. At 60 / 12 both policies
forward all four pairs and overlap saves 18 clocks.

With old delays 4 through 64 and new delays 1, 4, 8, 12, 20 and 32,
overlap wins 342 comparisons, ties 18 and loses six. All losses have new
delay 4 and old delay 5 through 10. This is a controlled grid for one
workload and one service mask. Its counts are not workload probabilities.

## Detect a stale lane before the output changes

The optional [C++ probe](../src/posted.hpp) stores a request tag and lane
alongside each external word. For retained and pending hits it records
the selected entry directly. The probe emits the accepted edge, address,
producer tag and lane for each word. This debug metadata is excluded from
the modeled storage. The ordinary build and probe must otherwise agree.

The [source checker](../verify/spill_source.py) counts physical requests
and looks up the preceding panel's store by generation and word address.
It checks reads at acceptance, including reads later cancelled. A separate
[calendar](../verify/split_k.py) checks scheduling and numerical results.
The [history check](../verify/recovery_history.py) covers stale responses
and address fences. The 732 runs cover 5,856 word sources.

For the 6 / 4 overlap case, a disposable C++ build suppresses only the write
of word 2 from store 3. At edge 49, word 2 comes from cancelled store 1
while word 3 correctly comes from store 3. With the original operands the
third output changes from 6 to 45. A second input makes both stores write
9 to word 2. Every ordinary trace field now agrees with the clean run.
The source checker still identifies the exact lane at 49.

This test observes the storage selected at reload. It cannot certify
changes downstream of that point or arbitrary corruption of its own tags.
The experiment covers serialized loads, one spill bank and simulated
timing. It does not estimate silicon area or measure a device.
