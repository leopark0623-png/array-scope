# How long should a reply ID stay reserved?

[ArrayScope](../README.md) · [C++ sizing tool](../src/replay_size.cpp) · [Independent checker](../verify/replay_size.py) · [Example captures](../examples/replay_boundary.json) · [Sweep results](../examples/replay_panel.json)

A delayed copy can look like a new reply if the receiver reuses its identifier too soon. A longer reservation protects the identifier but can also block new work. This experiment sizes the first-offer lifetime **H** for two duplicate replies on a shared port. The lifetime starts at each original acceptance. The receiver can reuse the same tag, slot and sequence at age H because response handling precedes reservation on that edge.

In the [matched read panel](READ_DELAY.md), 8,219 of 22,320 pairs lacked two guaranteed schedules at H = 20. **7,807 of those pairs completed under a longer lifetime chosen separately for each pair.** The other 412 required more than the supported 64 clocks. The original H = 20 results are unchanged.

## A two-read refusal

Multiply a 1 × 2 row by a 2 × 1 column with a one-entry FIFO and two bytes per beat. The source delays are 1 and 17 clocks. Each packet has two operand bytes. Sideband parity takes one beat per packet. Packed parity adds a byte and takes two beats. The signed dot product is (−126 × 125) + (−89 × 106) = −25184.

| Mode | First two original acceptances | Gap | Required H | At H = 20 | At H = 21 |
| --- | --- | ---: | ---: | --- | --- |
| Sideband | 5, 22 | 17 | 20 | Publishes at 25 | Publishes at 25 |
| Packed | 6, 24 | 18 | 21 | Unproven | Publishes at 27 |

The sender waits for both originals before offering either copy. Call the earlier original A and the later one B. The contract allows two future reset edges and one stalled awake edge per transfer. A copy must first appear by its inclusive deadline. Once offered, it owns the port until acceptance, even across a reset.

For packed parity, A expires at 6 + 20 = 26. The first possible copy edge is 25. Resets on 25 and 26 leave no legal offer for A, regardless of the order or READY. This is a **losing continuation** of the port contract. The recorded input actually resets at 0 and 1. If the sender can assume zero future resets, the same input completes at H = 20. The universal promise is stronger than success on this particular trace.

To exercise the boundary in the full model, the `interrupt` fixture moves the two resets to 23 and 24. With the initial resets removed, the originals now transfer at 4 and 22. A is first offered and discarded at clock 25, exactly 21 clocks after acceptance. The replacement job publishes at 50. The [event file](../examples/replay_boundary.json) also contains a 20-clock gap that fails even with zero reset allowance and a 64/65 lifetime boundary. Two original transfers are the minimum required to arm this injector.

## Compute the minimum

Use the B acceptance as time zero. The ages of A and B are g and 0. For each order i then j, let r be the per-copy lag minus its current age, clamped to at least one clock. S bounds low READY samples for one held transfer. R bounds total reset edges after arming.

1. The earliest awake offer of i without resets is at rᵢ.
2. With S stalls, j can first appear at max(rⱼ, rᵢ + S + 1) in the worst case without resets.
3. Add each original's age to its offer time. The larger age plus R gives the required H for this order. Resets can all land on the critical offer path. A reset spent delaying i cannot be spent again delaying j.
4. Take the smaller result over the two orders. For matched transport modes, use the larger of their two minima so both get the same H.

The [finite game](../verify/guarantee.py) independently explores legal reset, selection, intentional idle, READY and hold choices. The checker tests each order and adaptive selection at the proposed threshold and one clock below it, within the legal range. For larger values it tests rejection at 64. It does not certify the exact excess beyond 64. [Regression tests](../tests/test_replay_size.py) cover 3,456 small contracts, both orders, invalid inputs, large gaps, and a 63-delay sweep for each transport.

## Where the exclusions came from

The panel fixes both resets before any read. S = 1, R = 2, and the copy lags are 11 and 1. Each pair uses identical work and read delays, with one [seeded configuration](../examples/origin_sweep.py) per shape and layout. The larger gap g of the two modes determines the rejected pair's minimum H = g + 3. Offering A first attains this bound. A cannot be guaranteed sooner if the next two edges reset.

- **328 pairs with g = 18 or 19.** There is time for A on a quiet port but insufficient reset margin. A separate control retains H = 20 and promises zero future resets. Both modes complete in all 328 pairs under that narrower promise.
- **7,891 pairs with g ≥ 20.** By the first possible offer, A has already missed its deadline in at least one mode. No choice of service order, even with perfect readiness and no reset, can fix that at H = 20.

| Slow read | READY | Originally excluded | Reset margin | Late arming | Completed with sized H | Above cap |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | 2229 | 109 | 2120 | 2202 | 27 |
| 0 | 1011 | 2230 | 94 | 2136 | 2198 | 32 |
| 1 | 1 | 1875 | 65 | 1810 | 1702 | 173 |
| 1 | 1011 | 1885 | 60 | 1825 | 1705 | 180 |

The [runner](../examples/replay_size.py) compares the C++ event prefix through the second acceptance with the Python predictor. It checks rejection on the limiting side at H − 1, or at 64 if out of range. It then reruns both modes from the start at the common supported H and checks the original acceptance clocks again. The raw receiver samples, decoded events, operand mapping and products were checked across 3,358,252 sideband and 3,482,231 packed clocks. In this newly admitted subset, packed took longer in 6,254 pairs and tied in 1,553. The quiet control is separate and contributes no clocks to these totals.

## A longer lifetime can cost more than the extra beat

![Publication grows from 105 to 234 clocks for sideband and from 110 to 239 for packed parity.](../examples/replay_cost.svg)

For a 32-term dot product, H = 21 is enough for both modes. Raising H to 64 adds **129 publication clocks** to each. The sideband trace records 35 versus 165 clocks waiting for ID reuse. Packed records 9 versus 138. Some of those waits overlap changes to service order, so the wait counter alone need not equal the publication difference.

The [full sweep](../examples/replay_cost.csv) includes a counterexample to a simple rule that shorter is always faster. With ten reads, sideband takes 38 clocks at H = 21 and 37 at H = 32. Neither run waits for ID reuse. At clock 27 the longer window lets the [greedy arbiter](SHARE.md) accept a fresh reply before replaying A.

## Reproduce

Use Make, C++17 and Python 3.10+ from the project root.

```sh
make build/replay-size build/watch
printf '17 11 1 1 2\n18 11 1 1 2\n' | build/replay-size
printf '2 17 1 0 1 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift 0 fifo 1 2 shape 1 2 1 0\n' | build/watch --packed --slow-read 1
python3 -B -m unittest discover -s tests -p test_replay_size.py
python3 -B examples/replay_size.py --check
make replay-size
```

The sizing input is one line per contract with five decimal fields in order. Supply the positive acceptance gap, A lag, B lag, stall bound and reset bound. Lags range from 1 to 64 and bounds from 0 to 64. The output gives A-first H, B-first H and their minimum. The second row prints `21 23 21`. The probe prints `unproven` at H = 20. Change the field after `double` to 21 to obtain `end 27 -25184`. The final Make target checks the full panel and may take several minutes.

**Limits.** This is offline sizing from an observed gap. A real controller cannot silently extend an already active reuse timer after seeing the second transfer. Each replay starts with the chosen H. The 7,807 results do not establish one setting for every workload. The guarantee concerns first offers of two copies under the stated budgets. It does not cover arbitrary traffic, overall accelerator liveness, RTL timing or measured hardware.
