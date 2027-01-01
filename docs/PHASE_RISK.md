# Choose the write schedule before the job arrives

A fixed write schedule has to work even when the accelerator starts a few clocks late. The [request bound](WAIT_BOUNDS.md) limits the wait for one transfer. It says little about the time from the first input offer through the final commit. This experiment chooses a cyclic write shift that minimizes the worst job time while optionally limiting the worst wait for an individual request.

[Download the ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open the [launch grid](../phase-risk.html). In the first case, change **Known phase** from 0 to 2, then lower **Request limit** from 8 to 5. Select a cell to see the stalled prefix and the remaining work.

## A five-clock trade

The synthetic job multiplies a 2 × 2 matrix by a 2 × 7 matrix on a 2 × 2 mesh. Four tiles share a fair two-byte bus. Keep read mask `110010000101` fixed and rotate write mask `001001101100` to the left. The first case has no packing port limit. Both masks then advance together by the unknown launch phase. All counts include the commit clock.

| Left shift | Phase 0 | Worst job | A worst phase | Steady request bound |
|---:|---:|---:|---:|---:|
| 3 | 91 | 101 | 2 | 5 |
| 7 | 99 | 99 | 0 | 5 |
| 11 | 95 | 97 | 10 | 7 |
| 10 | 96 | 96 | 0 | 8 |

At phase zero, shift 3 is fastest. Shift 10 gives up five clocks at that phase to save five in the worst case. If every request must be served in five clocks, the best feasible shift is 7. Its worst job takes three clocks more than the unconstrained optimum. The limit is the maximum over both directions and all steady launch phases under legal competing traffic. It can be conservative for a particular job.

With [guarded packing](GUARDED.md) enabled on these masks, shift 10 still wins but its worst job takes 98 clocks. The seven-clock example shows why ties matter. Under a five-clock cap, shifts 1, 3 and 6 all guarantee 128 job clocks with direct output.

## Why a few runs cover the launch grid

Let m and n be the shortest repeating read and write lengths. For phase t and shift s, the raw mask indices are t modulo m and (t + s) modulo n. The launch period is the least common multiple of m and n.

1. **Start at the first read grant.** The first A transfer is valid immediately. The empty machine has no output to compete with it. During an initial read stall, the held payload stays fixed and no work advances. If the next set read bit occurs after d blocked clocks, add d to a C++ run beginning at that grant with both masks advanced by d. At phase 2 in the first case the first read bit is at position 4. Shift 3 therefore takes 2 blocked clocks plus 99 clocks of remaining work.
2. **Reuse equal grant phases.** For read grant position i and write position j, a launch can reach the pair precisely when j − i and s agree modulo gcd(m,n). This follows by solving the two index congruences for the grant clock. All shifts in one residue class visit the same pairs over a full period, possibly in a different order. With coprime periods every shift has the same worst case. Known-phase times can still differ.
3. **Maximize the blocked prefix.** For each grant pair, start immediately after the previous read slot. The maximum delay is the gap between those slots minus one. Shifting the launch earlier within this gap adds only blocked clocks. Thus every pair contributes an attainable worst time. A complete grid needs one run per set bit of the primitive read mask times n.
4. **Stop on a strict loss.** Search longer gaps first. Once any attainable time is greater than the best completed worst case, discard that class. Equality must remain in the search to retain every tie. Reject classes outside the optional request cap before simulating them. Complete mode still fills excluded rows for comparison.

The default 12 × 12 grid takes 60 C++ runs to reconstruct all 144 cells. The uncapped optimum takes 39 runs with early rejection. The five-clock cap reduces that to 15. These counts measure simulator invocations. They exclude Python bookkeeping and do not imply an equivalent speedup in elapsed time.

## Reproduce

From the project directory with Make, C++17, Python 3.9+ and Node.js 18+ installed, run

```sh
make phase-risk-check
python3 -B examples/phase_risk.py --complete
python3 -B examples/phase_risk.py --cap 5
python3 -B examples/phase_risk.py --guarded
python3 -B examples/phase_risk.py 1010000 1000100 --cap 5
```

The [solver](../examples/phase_risk.py) accepts nonempty binary masks of at most 64 bits containing a 1. The grid uses the shortest joint period and reports all original write offsets, including equivalent ones. To refresh the embedded examples, run `python3 -B tests/phase_risk_data.py --write` and repeat the checks.

- The [regression](../tests/test_phase_risk.py) directly simulates 1,210 shift and phase combinations across nine mask pairs and two packing configurations. The [independent calendar and pin checks](../tests/pin_reference.py) verify each direct job. The reconstructed times agree throughout. Complete mode uses 274 runs across these cases and the uncapped search uses 212. The direct count includes repeated phases of nonprimitive masks.
- For masks of lengths 63 and 64 with only bit zero set, 64 runs represent 258,048 cells. All shifts tie at a worst time of 2,050 clocks. Six cells, including a worst case, are replayed directly. The large grid is not exhaustively replayed.
- A separate 822 comparisons use artificial suffix costs across all valid mask pairs of lengths 1–4 and their distinct caps. Tests cover impossible caps, malformed masks, a blocked first read and the reset horizon. The [offline controls](../tests/phase_risk.cjs) run against a simulated DOM.

The reduction assumes this specific cold-start workload, fixed masks, an always-ready commit sink and no reset during execution. A reset at clock 9999 serves as the replacement probe's cutoff. The solver rejects evaluated durations reaching it. A free-running internal timer, an already active output or time-dependent commit readiness would require additional state. The grid models an unknown initial phase, with no jitter after launch. No physical timing, area, browser rendering or RTL equivalence is inferred.

[Back to ArrayScope](../README.md)
