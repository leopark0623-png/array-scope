# One pool, three jobs, one deadline

[Open the comparison](../partition.html) · [Input matrices](../examples/partition.txt) · [Solver](../partition.py) · [Exhaustive test](../tests/test_partition.py)

Can a 2 × 2 mesh finish the same interrupted workload in 450 clocks with 264 bytes of payload storage? At three clocks per layout change the best fixed split takes **466 clocks**. Allowing a single change here reduces that to **448 clocks**. Both executions accept exactly 322 output bytes. The deadline is an illustrative design constraint.

## Try the misleading comparison first

Open the viewer with 264 B and a cost of 3. Check **Try the fixed plan’s reset clock on both runs**. The flexible run now appears to finish in 310 clocks. It committed the 96 B update on clock 309, before the requested reset at 320. The 112 B retry never ran. Uncheck the box to restore the same work. The sensitivity plot always uses matched work.

The comparison cancels the update on the edge immediately after its 82nd accepted output byte, two bytes into the last 16 B tile. With identical row order and two-byte beats, this fixes both tile position and byte offset. The absolute reset clock is 320 for the fixed plan and 302 for the flexible one. Clocks start at zero and elapsed time includes the last commit edge.

## Where the difference comes from

Synthetic jobs have shapes M × K × N of 8 × 4 × 4, 2 × 4 × 12 and 2 × 4 × 14. Input values are signed bytes. Each output word is four bytes. Readiness masks repeat from clock zero across all three jobs, including setup and reset.

| Resource or event | Fixed | Flexible |
| --- | ---: | ---: |
| Budget for panel cache and staging | 24 B | 24 B |
| First job, slots + stage | 2 + 4 B | 3 + 0 B |
| Update and retry, slots + stage | 2 + 4 B | 2 + 4 B |
| First result available after | 200 clocks | 178 clocks |
| Setup clocks paid | 0 | 3 |
| Accepted input bytes | 216 | 168 |
| Accepted output bytes | 322 | 322 |
| Elapsed clocks | 466 | 448 |

The first job alternates two B panels across four tile rows. A third slot keeps both panels alongside the active A panel. Avoiding six reloads saves 6 × 8 = 48 B. Each later job has only one tile row. Two slots suffice for reuse there, and four staging bytes hide reads during computation. Slot count and stage size may leave memory unused. For example, a 2 + 4 B layout needs only 20 input bytes.

Bank A retains 128 B. Bank B fits the larger of 96 and 112 B. These fixed banks leave 24 B for inputs at 264 B total. Slot width stays at 8 B across the stream. The [retention model](RETENTION.md) now admits a sequence if both banks plus the **largest per-job sum** of cache and stage fit. This includes an unused retry. Separate maxima of cache and stage would charge for 28 input bytes even though the 24 B cache never coexists with staging.

| Total budget | Best fixed clocks | Best flexible clocks |
| ---: | ---: | ---: |
| 263 B | 466 | 466 |
| 264 B | 466 | 448 |
| 266 B | 466 | 436 |
| 267 B | 466 | 436 |
| 268 B | 422 | 422 |

Three clocks per change are included above. At 264 B a cost of 5 still meets the deadline, while 6 takes 452 clocks. At 20 the flexible plan takes 464 clocks. At 21 it chooses the fixed layout. Periodic ready signals make the cost curve stepwise. These thresholds apply only to the stated workload and masks.

## Does the starting phase matter?

Yes. Rotate all three readiness masks left by the same offset and derive a new reset clock from byte 82. Six offsets cover their joint period. The same layout wins all twelve searches at 264 B, yet the cost of five misses the deadline at offset one. The viewer uses offset zero.

| Setup clocks | Offset 0 | 1 | 2 | 3 | 4 | 5 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 448 | 447 | 446 | 445 | 450 | 449 |
| 5 | 448 | **451** | 450 | 449 | 450 | 449 |

To reproduce the 451-clock case, use the flexible command below with read mask `001`, commit mask `10`, setup cost 5 and reset at 304. The [phase regression](../tests/test_partition.py) replays every column in C++.

## Replay the three cases

Run in the project root with Python 3.10+ and a C++17 compiler. The following shell function emits the full JSON trace.

```sh
make
replay_partition() {
  ./build/arrayscope --resume 1 --replace 1 --trace 1 --retain 1 --audit-output 1 \
    --size 2 --order row --bandwidth 2 --read-ready 100 --write-ready 1 \
    --commit-ready 01 --capacity 264 --later-splits 2:4,2:4 --switch-cost 3 \
    "$@" < examples/partition.txt
}
replay_partition --cache 2 --stage 4 --reset-at 320
replay_partition --cache 3 --stage 0 --reset-at 302
replay_partition --cache 3 --stage 0 --reset-at 320
python3 -B examples/partition_study.py
python3 -B -m unittest discover -s tests -p test_partition.py -v
make check
```

The first layout uses the ordinary cache and stage flags. Each subsequent pair gives slots and stage bytes. A changed layout takes effect at job entry and starts with a cold cache. Its setup charge produces idle `switch` frames with the old publication visible. Reset can cancel setup. The retry compares its layout to the one selected at update entry, even if setup was interrupted. This is an abstract switching penalty. It does not model physical data migration.

## Search and independent checks

The [planner](../partition.py) considers every integral feasible slot count and stage size, including slack. It minimizes elapsed clocks, then layout changes, then the lexicographic sequence of pairs. The fixed search requires the same pair throughout. The offline solver knows the jobs, masks and cancellation rule in advance.

The state after a job contains the last split and the next clock modulo the least common multiple of the three mask lengths. All input state is cold at the next job, and the visible result is determined by the job boundary. For a common state every continuation pays the same setup and sees the same readiness sequence. Keeping the earliest prefix is therefore exact. Equal times use the same tie breakers as the final comparison. The solver caches per-job service durations by starting phase and split.

The Python calendar predicts timing. The [C++ validation](../examples/partition_study.py) replays each selected plan, including its exact reset, and checks port frames, output bytes, occupancy and final signed values. Separately, the exhaustive test obtains reset clocks from C++ store logs, then runs all 1,000 layout triples at 264 B and 64 more for a smaller case with partial tiles, holds and different masks. It verifies both optima without using the planner's duration cache. Other tests cover reset during setup, malformed splits, capacity rejection and 32 seeded streams.

The solver targets small examples with valid model inputs, at most 64 input bytes and at most 128 layouts. The C++ trace limits still apply. There is no synthesized memory, physical clock estimate, reader contention or measured device speedup here.
