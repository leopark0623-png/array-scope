# Did the mesh move, or did the recording change?

[Interactive experiment](../masked.html#witness) · [Replay driver](../src/replay.cpp) · [Decoder](../verify/phase_evidence.py) · [ArrayScope](../README.md)

At stream clock 29, an early advance and a damaged recording produce exactly the same [mesh phase](MESH_PHASE.md). Even a complete trace of the memory port fails to resolve this pair. A second bit that tracks work at the mesh can help. Its usefulness depends on where the wave is.

## Compare the two explanations

Download the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). Open `masked.html` at section 05. Select clock 34. The inputs have stopped arriving. The final active cell still multiplies, so selecting **Corner MAC** distinguishes a moved hold from a recording error. Toggle the cause, then hide both samples to see why the distinction disappears.

From the project root, use Make, a C++17 compiler, Python 3.10+ and Node.js 18+.

```sh
make phase-evidence-check
build/replay 3 --phase < examples/phase-early.txt > build/phase.txt
cmp build/phase.txt examples/phase-observed.txt
build/replay 3 --activity < examples/phase-request.txt > build/request.txt
build/replay 3 --activity < examples/phase-early.txt > build/early.txt
cmp build/request.txt examples/activity-bit.txt
cmp build/early.txt examples/activity-shift.txt
python3 -m verify.phase_evidence 3 examples/phase-request.txt build/phase.txt build/request.txt
python3 -m verify.phase_evidence 3 examples/phase-request.txt build/phase.txt build/early.txt
```

Run the two diagnostics separately. Each intentionally exits 1. Both report replay clock **9**, corresponding to stream clock **29**. With the same phase file the first verdict is `bit` and the second is `shift`. Commands use zero-based clocks.

| Stream clocks 29 and 30 | One phase bit flipped | Advance one clock early |
| --- | --- | --- |
| Actual advance | 01 | 10 |
| Phase before recording | 10 | 00 |
| Phase received | 00 | 00 |
| Input or corner activity | 01 | 10 |
| Memory valid and ready | 00, 00 | 00, 00 |

The expected stimulus stays fixed for both diagnostics. Replaying it generates a reference. For diagnosis, the second channel must be sampled on the run under investigation. Recreating it from the expected stimulus would assume the very timing being tested.

## Observations from the controller

The [experiment](../examples/phase_evidence.py) builds an instrumented copy of the unbanked C++ controller in a temporary directory. It first checks that the unchanged schedule reproduces the production JSON. It then moves one hold across one advance, including a hold after the final product and before retirement. Each run executes the controller again with a four-byte port, patterned readiness and the same synthetic operands. The alternative explanation keeps the baseline run and inverts just one recorded phase sample.

Each of four 5 × 9 by 9 × 5 products uses a 3 × 3 mesh, four tiles and 18 possible exchanges. Signed, varying with zero B, constant and all-zero jobs give identical separation counts. The 72 comparisons are deterministic tests of 18 positions, with no estimate of real fault prevalence.

| Second observation alongside phase | Distinct pairs per input | Across four inputs |
| --- | ---: | ---: |
| Memory valid, ready, panel, target, offset and data | 0 / 18 | 0 / 72 |
| Any valid incoming lane | 16 / 18 | 64 / 72 |
| Bottom-right active cell takes a product | 11 / 18 | 44 / 72 |
| Either activity event | 18 / 18 | 72 / 72 |

For these jobs the controller services lookahead on both holds and advances. Tile duration stays fixed. The six memory fields match over all 159 stream clocks. Controller phase and step labels would give away the answer and are excluded. The viewer displays just valid and ready from that comparison. Other configurations can couple memory service to compute progress.

The replay contains 57 mesh clocks and four local clears. Each clear is a zero placeholder with no corresponding memory clock. The experiment checks each shifted run against the baseline clock map, panel bytes, an explicit changed schedule, packed C++ replay, an isolated probe, independent Python prefix sums and the complete matrix product. The normal residency checker assumes the original schedule and is applied only to that baseline.

## Why a gap remains

On advance number *s* starting at 1 in an H × W tile of depth K, input lanes are active through *K + max(H,W) − 1*. The last active cell consumes products from *H + W − 1* through *K + H + W − 2*. The [C++ sampler](../src/mesh_phase.hpp) ORs incoming validity with a change in the low bit of that cell's product counter. It remembers one previous bit and clears it at the start of each tile. Zero-valued products still count. Holds have no incoming transfers.

The number of advances between those two intervals is **max(0, min(H,W) − K − 1)**. The [shape test](../tests/phase_shapes.cpp) checks the position and length of each gap with zero operands. For H and W from 1 to 16 and K from 1 to 128, **1,015 of 32,768** shapes have a gap, covering **4,200 of 2,605,056** advances. This sweep counts advances without a pulse. It does not enumerate all possible fault schedules.

Select **K = 1 · 6**. In a 3 × 3 outer product, the last input arrives on advance 3 and the first corner product occurs on advance 5. Moving the fourth advance across a hold changes neither activity signal. At stream clocks 6 and 7, schedules `111011` and `111101` produce the same two-channel recording after one phase flip in the first schedule. Other register fields might distinguish them.

## Recording contract and limits

Supply packed requested pins followed by phase and activity files. Each file contains one ASCII digit per replay clock with an optional final LF or CRLF. Both channels require zero at every clear. Use `?` for an unavailable non-reset activity sample, keeping its slot. The default `--mode either` expects the combined bit. Use `--mode ingress` or `--mode corner` for a single source. Never compare across a reset.

The decoder matches the complete recording against an intact run, a single phase flip, or a single adjacent hold exchange. One differing phase sample at t can describe an exchange only if requested controls at t and t+1 are opposite within the same tile. Exchanging them also exchanges those two activity slots. Either candidate may be eliminated by any incompatible observed slot. Exit 0 means `clean` under these assumptions. Exit 1 covers `bit`, `shift`, `ambiguous` and `inconsistent`. Exit 2 signals invalid input.

Both channels together need 122 logical bits for this 61-clock fixture, excluding framing and any missing-data mask. The activity tap uses extra routing, a valid reduction and access to an internal product counter. Both channels share model state. They offer no guarantee against common failures, corrupted activity, missed clocks, arithmetic errors or arbitrary schedule changes. All results are from software models. RTL behavior, implementation cost and physical timing remain unmeasured.
