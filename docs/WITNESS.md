# Which read supplied the wrong byte?

At edge **55**, lane 0 should carry −52. A temporary faulty C++ build sends −53 on the correct tag, slot and sequence. All 15 outputs still agree with the clean run. Change a single multiplier from zero to one and the same fault lowers C[0,2] from 198 to 197.

![Clock edges for a cancelled byte and two controlled products](../examples/cancelled.svg)

## Reproduce the injection

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and run these commands at its root with Make, C++17 and Python 3.10 or later.

```sh
make build/watch
python3 -B examples/reused_reply.py --check
python3 -B -m unittest discover -s tests -p test_witness.py -v
python3 -B examples/origin_sweep.py
```

The [experiment](../examples/reused_reply.py) builds a temporary copy of the stream model. It saves the first byte of a cancelled transfer on wire ID (1,1,0) and substitutes it on the next use of that ID **before** the receiver and observer see the packet. Both observed and unobserved instances run this fault. The normal build and its source remain unchanged. This is a deliberate simulation fault.

A 5 × 5 by 5 × 3 product uses six tiles on the 2 × 2 mesh. Each of the three jobs has its own signed input. The two experiments change only B[2,2] of job 2. Each experiment compares the faulty run with a clean run using the same matrices.

| B[2,2] | Clean C[0,2] | Faulty C[0,2] | Different trace records | Clocks in each run |
|---:|---:|---:|---:|---:|
| 0 | 250 | 250 | 1 of 415 | 127 |
| 1 | 198 | 197 | 2 of 415 | 127 |

The rightmost tile covers rows 0 and 1 and only column 2. Wave 2 supplies A[0,2] to row 0. The other four products in this dot product sum to 250. That makes the change in the result exactly (−53 − (−52)) × B[2,2]. Only this tile's copy of the operand is faulty.

## Follow the ID across reset

The [saved witness](../examples/cancelled.json) records the masked case. Edges, records, jobs and matrix indices start at zero.

- Job 1 issued the read at 20. Reset at 25 cancelled it. The receiver dropped it at 30, carrying −53 on lane 0.
- The same physical slot was last issued at 38 with sequence 2. Looking up the slot alone would identify the wrong predecessor.
- Job 2 issued the full ID again at 52. Record 168 reports the first difference at edge 55. The reference maps this lane to bank 2 of A and tile origin (0,2).

Only the event strings come from the capture. The [diagnostic](../verify/witness.py) follows the matching reference prefix, reconstructs the expected request, and tracks original replies, copies and in-order collection separately. It labels the expected side even when the observed ID itself is corrupt. A matching earlier value is evidence to investigate. The controlled injection establishes causality in this example.

## Replay or compare a capture

```sh
python3 -B -m verify.witness replay examples/cancelled.json > build/observed.txt
python3 -c 'import json; print(json.load(open("examples/cancelled.json"))["stimulus"])' > build/job.txt
build/watch < build/job.txt > build/clean.txt
python3 -B -m verify.witness compare build/job.txt build/clean.txt
python3 -B -m verify.witness compare build/job.txt build/observed.txt > build/failure.json || test "$?" -eq 1
cmp examples/cancelled.json build/failure.json
```

Use one canonical [shaped watch input](SHAPE.md) per comparison. [Explicit matrices](OPERANDS.md) are optional. The capture must contain exactly one case, including its end record. A clean comparison exits 0. A mismatch writes JSON to stdout and exits 1. Invalid input, an unproven schedule or a failed replay exits 2. Keep the stimulus and any captured data private unless approved for sharing.

The witness stores the stimulus and a single replacement span between matching prefix and suffix records. Replay regenerates the Python reference, checks both record digests, recomputes the diagnosis and checks a fresh clean C++ run before printing the reconstructed observation. Rebuilding the injected model is a separate test. The format preserves records, including extra or missing lines, and normalizes line endings. Multiple widely separated changes can make the span large. The first difference is a position in the expected stream, so a missing event may be followed by an unrelated observed event at that position.

## Coverage and limits

The [seeded sweep](../examples/origin_sweep.py) varies link order, depth, width and delay across 1,116 shapes and five bank layouts. Of 5,580 cases, 5,296 completed and 284 lacked a deadline guarantee. Excluding those 284, the audit followed 438,569 issues, including 388,245 reuses of a full ID, and checked 1,695,615 lane samples against coordinates and job numbers. Repeated offers count as separate samples. The [tests](../tests/test_witness.py) also remove each of the 415 records in turn and check the first divergent position.

These counts cover a software bus model. There is no claim of physical bank probing, RTL equivalence or exhaustive timing coverage.
