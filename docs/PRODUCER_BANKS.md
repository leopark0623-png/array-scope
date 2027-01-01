# When does a third output bank help?

[Explore all 189 pairs offline](../producer-banks.html) · [Reproduce the inputs](../examples/producer_banks.py) · [Reader contract](BANK_READER.md)

A slow reader still owns job 0 when job 1 publishes. Can job 2 start? With two banks the reader can block reuse of bank A while bank B holds the latest complete result. A third bank lets the producer start immediately. The cost depends on the shapes of the results. The benefit depends on which bus and publication slots the producer can still catch.

## Read the replay

Use **Longest delay** first. Clocks are zero-based. The reader requests job 0 at clock 64 and accepts one signed word at clocks 65, 71, 77 and 83. Its first valid offer binds the source even though the reader stalls. Job 1 publishes at clock 66 in both runs.

| Event | Two banks | Three banks |
|---|---:|---:|
| Job 2 waits for a free bank | 67–83 inclusive | No wait |
| Job 2 starts | 84 | 67 |
| First commit offer | 101 | 81 |
| Job 2 publishes | 106 | 82 |
| Reader completes | 83 | 83 |
| Output budget | 40 B | 52 B |
| Total payload budget | 68 B | 80 B |
| Peak live payload | 49 B | 54 B |

In the three-bank run, inspect clock 82. Job 2 is visible, yet the reader still needs the last word of job 0. It accepts **22** on clock 83. Both runs produce the same final signed words **−16256, 0, 16384**.

The read and write masks continue advancing during the 17 blocked clocks. This shifts the first commit offer by 20 clocks. The [observed receiver](OBSERVED.md) needs a prior offer and grants only clocks congruent to 2 modulo 8. Thus 20 clocks between offers become 24 clocks between publications. Select **Hidden wait** to see the converse. With mask `110011`, the last acceptance moves to 67. A one-clock wait still lets both jobs publish at 82.

## Matched sweep

Each row covers all 63 nonempty six-bit periodic reader masks at request clock 64. Mask index zero applies at clock zero. Inputs, fair producer arbitration, read mask `101`, write mask `1001` and commit mask `00100000` stay fixed. Cells count pairs by clocks saved at **final publication** with the third bank.

| Words per read beat | 0 | 8 | 16 | 24 |
|---|---:|---:|---:|---:|
| 1 | 4 | 48 | 6 | 5 |
| 2 | 44 | 18 | 1 | 0 |
| 4 | 60 | 3 | 0 | 0 |
| Total | 108 | 69 | 7 | 5 |

For this workload the extra 12 B helps in 59 of 63 single-word cases and only 3 of 63 four-word cases. Each pattern receives equal weight. These counts describe the sweep, not the likelihood of a stall in an application.

## Run and verify

From the project directory with GNU Make, a C++17 compiler, Python 3 and Node.js 18+ installed, run

```sh
make producer-banks-check
python3 -B examples/producer_banks.py
```

To rebuild the embedded data after an intentional model change, run `python3 -B tests/producer_demo.py --write` and repeat the check. The checked-in page needs no server or dependencies.

The stream pin probe accepts `--producer-banks 2` or `3` with a retained reader and no reset. The [capture helper](../examples/stream_pins.py) sends three matrix pairs in the same order as the [retry experiment](RETAINED_PINS.md). In this mode the third pair always runs. Omitting the option preserves the reset and fallback behavior.

- Job 0 writes A. Job 1 writes B. Job 2 reuses A or writes C. A reader starting on a publication edge sees the new result. A bank released on edge t is reusable at t + 1. During `bank_wait` the producer reserves no pending bytes, makes no transfer and holds the mesh. A read bound to B cannot block allocation of A.
- For result sizes X, Y, Z in bytes, reserve max(X,Z) + Y with two banks and X + Y + Z with three. Added storage is min(X,Z). Here X, Y, Z are 16, 24, 12. Two six-byte input slots and 16 staging bytes add 28 B in either case. The payload budget excludes control, tags, host buffers and trace storage.
- The opt-in trace adds `footprint.bank_c` and per-edge `held_bytes`. Live payload includes the displaced result until its last acceptance, the visible result, accepted pending bytes, cache and staging. Reader-only clocks after publication remain in `reader.beats`.
- The [Python calendar](../tests/pin_reference.py) computes the last acceptance by dividing the final beat index into full mask periods and a slot within one period. It schedules the third job independently and checks every producer edge, byte route, PE state and snapshot. The [reader reference](../tests/reader_reference.py) checks every offered word. [Tests](../tests/test_producer_banks.py) include 100 additional seeded pairs, boundary requests, invalid settings and trace corruption. The [demo check](../tests/producer_demo.py) compares the embedded records with freshly verified runs. Node checks interaction in a mock DOM.

This is a bounded software model of three cold-cache jobs and one reader with a dedicated read path. There is no arbitration between the reader and producer, sustained queue, physical RAM mapping, synthesis result or external RTL measurement. The clock comparison ends at producer publication, which can precede reader completion.
