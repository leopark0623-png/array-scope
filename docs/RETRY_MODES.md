# When a lead disappears under backpressure

[Timing explorer](../retry-modes.html) · [Sampler](RETRY_CAPTURE.md) · [Swap protection](RETRY_SWAPS.md) · [ArrayScope](../README.md)

For the same signed 3 × 3 product, delaying slot reuse by one clock can move a bank request away from an expensive issue phase. The next tile can then land on that phase repeatedly. **An earlier response and an earlier commit answer different questions.**

## Follow the reversal

Extract the project ZIP, open `retry-modes.html` locally and choose **Lead lost**. Both schedules start at clock zero with READY high. The bank takes 24 clocks except at issue phase 35 modulo 64, where it takes 64. Select grants 3, 5 and 7.

| Grant | Direct issue → accept | Registered issue → accept | Registered minus direct acceptance |
| ---: | ---: | ---: | ---: |
| 3 | 99 → 163 | 100 → 124 | −39 |
| 4 | 163 → 227 | 124 → 148 | −79 |
| 5 | 241 → 265 | 163 → 227 | −38 |
| 6 | 265 → 289 | 227 → 291 | +2 |
| 7 | 289 → 313 | 291 → 355 | +42 |
| 8 | 313 → 337 | 355 → 419 | +82 |

Direct issues 3 and 4 hit phase 35. Registered issues 3 and 4 avoid it. But registered issues 5 through 8 land at 163, 227, 291 and 355. Each returns exactly one 64-clock period later, lining up the next request with the same slow phase. Direct issue 5 begins a new tile at phase 49 and breaks the pattern. The registered run commits at clock 607 and the direct run at 523, an **84-clock penalty**.

Across 20,480 synthetic pairs, 1,431 have at least one earlier registered response. Of those, 1,013 finish earlier, 318 tie and 100 finish later. These are counts over the specified sweep, not estimates of real traffic frequencies.

## A collision without any recorder error

Choose **Five-sample collision** and **Show conflicting case**. At READY `1110`, delay 26 and phases 34 and 36, both runs commit at 451 in both cases. Only grants 3 and 4 differ. At grant 3 the direct acceptance changes from 124 to 126 while the registered acceptance stays at 125. The correct first earlier grant changes from none to 3.

The previous plan retained grants 1, 2, 5, 7 and 14. Pooled across eight patterns, 35 of its 2,507 distinct words have conflicting labels, affecting 2,207 pairs. Choose **Seven shared samples**. Adding 3 and 4 resolves all 20,480 pairs with 2,938 distinct words. The decoder can return the first earlier grant without knowing the pattern, delay or phase. It does not reconstruct the full trace or predict the commit.

## What the recorder costs

Each run retains six low bits of the acceptance clock at each selected grant. Both runs use identical, fixed positions. The common plan requires 84 bits per pair, compared with 180 for all 15 positions. **Fit this READY pattern** uses a separate selection and decoder per known mask. Local payloads average 45 bits per pair with equal weighting. This excludes configuration, counters, lookup storage, any mask identifier and error flags. The C++ runner prints logical bits as text.

| READY | Local positions | Bits per pair | Cases ambiguous with old plan within mask | Earlier response but later commit |
| --- | --- | ---: | ---: | ---: |
| `1` | 1, 2, 5, 7, 14 | 60 | 0 | 49 |
| `10` | 1, 2, 4, 10 | 48 | 0 | 0 |
| `1110` | 1, 2, 3, 4, 9 | 60 | 2,102 | 9 |
| `011` | 1, 2, 3, 14 | 48 | 77 | 4 |
| `11101` | 1, 2, 3 | 36 | 27 | 5 |
| `11110` | 1, 2 | 24 | 0 | 0 |
| `01111` | 1, 4 | 24 | 0 | 0 |
| `11111110` | 1, 2, 5, 7, 11 | 60 | 0 | 33 |

The local counts total 2,206. Pooling also admits cross-mask conflicts. Every mask repeats from clock zero and controls both runs. Each has 40 slow delays (25–64) at 64 phases. Other table entries stay at 24. The [workload](../tests/retry_pair.hpp) uses four banks, a 2 × 2 array and two cancelled requests at reset clocks 14 and 28. The first earlier grant compares matching live responses after both cancellations.

## Why seven is minimal

Each row gives two settings whose correct labels differ. The last column lists **every** position where the full acceptance clocks differ on either side. A valid fixed plan must intersect each set. The seven sets are disjoint, so even wider counters would need seven positions. This argument also applies when the decoder knows the mask but the recorder cannot move its taps.

| READY | Delay and phase A | Delay and phase B | Differing positions |
| --- | --- | --- | --- |
| `1` | 26, 11 | 26, 51 | 1 |
| `011` | 27, 12 | 27, 36 | 2 |
| `011` | 27, 36 | 27, 60 | 3 |
| `1110` | 26, 20 | 26, 60 | 4, 6 |
| `1` | 27, 17 | 27, 41 | 7 |
| `11111110` | 28, 33 | 28, 57 | 5, 10 |
| `1` | 33, 27 | 47, 13 | 14, 15 |

At READY `1`, delay 56, phases 35 and 59, all 15 five-bit readings coincide while the labels differ. Together with the seven-position lower bound, this proves the 84-bit minimum for a shared, nonadaptive, symmetric schedule using uniform low-bit widths. Variable widths, unequal sides and other encodings remain open. Local plans are minimum counts at six bits, found by [searching the distinguishing sets](../retry_capture.py).

## Verify from source

Use C++17, Make, Python 3.9+ and Node.js 18+.

```sh
make retry-modes-check
word=$(printf '26 36 6 8287\n' | build/retry-sample --ready 1110)
python3 -B examples/retry_modes.py --decode "$word"
```

The replay prints candidate 3. Label 0 means no earlier grant. The input fields are delay, phase, width and selection mask, with the lowest bit selecting grant 1. Each line contains direct readings followed by registered readings, most significant retained bit first. The default READY is `1`. Only `--audit MASK` appends the two commit clocks.

The [driver](../examples/retry_modes.py) runs the [online sampler](../tests/retry_sample.cpp) in three configurations per case. It checks common and local captures against full timestamps. The full target uses [independent Python scheduling and grant identity checks](../examples/order_replay.py) to verify every response and commit. Use `python3 -B examples/retry_modes.py --jobs 2` for a lighter check without the full calendar replay. Use `--write` to regenerate the embedded viewer data after the reference check. [Boundary tests](../tests/test_retry_modes.py) and [mock DOM checks](../tests/retry_modes.cjs) cover the counterexamples and controls.

## What still fails

- **Unmodeled READY.** At `1011`, delay 57, phase 27, the answer is grant 11. The 84 bits match the supported `10`, delay 56, phase 27 case with answer 0. The runner rejects unsupported masks. A detached word carries no such protection.
- **Exchanged records.** A separate Python audit exchanges every pair of complete observations on one side at a time. Across 4,300,800 swaps, 12,835 produce a wrong known label and 3,066,847 change the payload. The previous five-sample protection schedule lets 14 wrong labels through. Rebuilding the conflict graphs gives 20 and 77 edges respectively. With the block replay constraint, the first valid schedules use four symbols to prevent wrong known labels and ten to detect every payload change. These are offline search results. The seven-sample C++ capture assumes intact records.
- **Physical implementation.** All numbers come from synthetic simulation. No hardware timing, silicon area or RTL equivalence is claimed.
