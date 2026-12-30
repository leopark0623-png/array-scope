# Two cancellations, two slots

[ArrayScope](../README.md) · [Offline replay](../double-reset.html) · [Python reference](../examples/double_reset.py)

A reset invalidates the computation, but memory may still own its reply. A second reset can cancel the retry while the original reply is still due. Overwriting the cancelled packet would silently lose one transfer. Counting a READY pulse on the reset edge as a discard would free a slot too early.

## Reproduce

From the project directory, use Make, a C++17 compiler, Python 3 and Node.js.

```sh
make double-reset-check
python3 -B examples/double_reset.py --lag 13 --second 24
python3 -B examples/double_reset.py --lag 13 --second 25
python3 -B examples/double_reset.py --mask 1 --lag 21 --second 20 --slow
python3 -B examples/double_reset.py --mask 1 --lag 64 --second 20
```

Open the replay locally after extracting the project ZIP. Select **Reset on discard** and step from clock 23 to 24. Both requests remain outstanding. Move the collision slider to the second case to delay reset by one clock and inspect which reply leaves at 24.

## Admission rule

Each run starts with a cold reset at zero. The same replacement job is retried twice. The first two attempts each stop between their first registered bank grant and its would-be acceptance, inclusive of the acceptance edge. The first legal reset is one clock **after** the grant.

1. Reset cancels the live grant before any transfer. Both payloads keep their original issue times and latched due times.
2. On other clocks, the earlier due reply owns the return port. An equal deadline goes to the earlier issue. A held packet keeps its payload until READY.
3. A discard can free a slot for a grant on the same edge. After the second cancellation, **first** permits a new grant with one free slot. **all** requires all obsolete packets to leave. Both rules allow the next panel loads to proceed and both use the same two slots. There is at most one live request.

The example uses a 2 × 2 mesh, four banks and 4 bytes per input beat. Two return slots permit up to 8 bytes of modeled payload, excluding ownership metadata. This is a capacity bound. It gives no estimate of synthesized area. Each signed product below is −128 × 127 = −16,256.

## Reset wins over READY

The first two issues occur at 11 and 23. Both are due at 24. READY pulses every 64 clocks starting at 24. The first reset is at 12. All times are zero-based model clocks.

| Second reset | Discard clocks | First free grant | Wait for both grant | Commit under either rule |
| ---: | --- | ---: | ---: | ---: |
| 24 | 88, 152 | 88 | 152 | 219 |
| 25 | 24, 88 | 31 | 88 | 157 |

At 24, reset suppresses the discard. The first free slot lets the retry issue 64 clocks earlier, but its reply still waits behind the second cancellation until 216. Moving reset to 25 lets the first discard complete at 24. Changing the first latency from 13 to 14 instead puts issue 23 ahead of issue 11 despite its younger age.

## An earlier grant can cost 64 clocks

![First-free savings for two settings of phase 29](../examples/double-reset.svg)

Here READY is always high, the grants are at 9 and 19, and resets occur at 10 and 20. The latency table repeats every 64 clocks. Sweep the entry at phase 9 from 1 through 64, with every other entry set to one except the indicated phase 29. Positive savings mean the first free rule commits earlier.

| Phase 29 latency | Earlier | Equal | Later | Commit clocks saved |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 43 | 21 | 0 | 0 to 108 |
| 64 | 1 | 20 | 43 | −64 to 44 |

With phase 9 set to 21 and phase 29 set to 64, the cancelled packets leave at 21 and 30. First free issues at 29, waits until 93 and commits at 97. Waiting one more clock issues at 30, receives at 31 and commits at 33. Conversely, when phase 9 takes 64 clocks and phase 29 takes one, waiting for both hits phase 9 again at 73. Commit moves from 33 to 141. The earlier result still has an outstanding reply until 73.

## Verification and scope

The [C++ model](../src/stream.hpp) exposes this experiment on the monitored tagged flight path. Replace the single reset option with `--response-resets T,U --refill-after first` or `--response-resets T,U --refill-after all` and use `--trace-retirement 1`. The example builds the complete command. The singular option retains its original contract.

* `response_resets` and `aborted_issues` are in cancellation order. `return_path.drops` lists issue and discard clocks in service order through commit. The singular `drop` is the latest discard by commit or −1. `cancelled` describes the last interrupted attempt.
* [Retirement](RETIREMENT.md) records any later transfer separately. The C++ model checks the published matrix on every extra clock.
* Python builds a launch and bank calendar from the operands and pins, reserving the first discard before considering new grants when both slots are full. A [separate audit](../verify/return_path.py) reconstructs outstanding owners and lanes from the trace. The tests corrupt ownership, capacity, reset timing and discard records to ensure the checker rejects them.
* The five-mask sweep covers 1,426 legal second-reset times across 64 delay settings per mask. Of those, 423 precede the original discard, 26 coincide and 977 follow. Both rules run on every case. The two phase-29 sweeps above are separate comparisons. The replay embeds 128 timing pairs and three collision cases. Node tests its controls with a mock DOM.

These are synthetic software traces with fixed input and output masks. The model uses issue timestamps for identity, without finite tag wraparound. A third cancellation, reset after partial accumulation, external RTL simulation and hardware timing remain outside the experiment.
