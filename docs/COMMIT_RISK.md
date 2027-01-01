# When can the receiver use the result?

A write handshake transfers bytes into private storage. The receiver publishes a complete matrix only on a separate commit handshake. If the commit sink stalls, even a schedule that minimizes the time of the last write can miss a deadline.

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open the [commit replay](../commit-risk.html). Compare **Shift +10** at launch phases 0 and 12. Then select **reset at 102** and jump to that clock. The top panel uses captured C++ events. The bottom panel computes deadline counts from saved durations.

## Two launches that look the same to the bus

The [four-tile job](PHASE_RISK.md) multiplies a 2 × 2 matrix by a 2 × 7 matrix. The example uses a fair two-byte bus, direct output and an empty array at launch. Read and write masks are `110010000101` and `001001101100`. The receiver accepts commits on `00100000`. Rotate only the write mask left by the selected shift, then advance all three masks together by the launch phase.

| Write shift | Worst with immediate commit | Worst over first 12 launches with stalls | Worst over all 24 | First worst phase | Later than 101 clocks |
|---|---:|---:|---:|---:|---:|
| +10 | 96 | 99 | 103 | 12 | 2 of 24 |
| +11 | 97 | 99 | 101 | 22 | 0 of 24 |

Shift +10 wins when the receiver is always ready. At phases 0 and 12, the first commit offer occurs at local clock 95 in both runs. Phase 0 accepts at 98. Phase 12 accepts at 102. Counting from zero gives 99 and 103 elapsed clocks. Adding the maximum seven stalls to every shift's worst base duration also picks +10, with bounds of 103 and 104. That estimate overlooks which delays are reachable. Only +11 meets the 101-clock deadline at every phase.

## Cancellation at the last edge

For shift +10 at phase 12, clock 94 transfers the last bytes. Clocks 95–101 hold the commit offer with all 56 bytes pending and no visible result.

| Reset scheduled at | State after clock 102 | Final visible result |
|---|---|---|
| 102 | Reset discards all 56 bytes before acceptance | Replacement product −128 × 127 = −16256 at clock 118 |
| 103 | The original commit has already succeeded | Original 14 signed 32-bit words at clock 102 |

The probe ends at successful commit. The second row does not exercise a reset after publication. In the first row, the replacement inherits the absolute mask phase. The [regression](../tests/test_commit_risk.py) checks each reset clock from 95 through 103. It also injects early visibility at 101 and requires the [independent checker](../tests/pin_reference.py) to reject that trace.

## Count late launches without simulating the joint period

The [projector](../examples/commit_risk.py) starts with the [complete read/write grid](../examples/phase_risk.py). Let P be its period, Q the shortest repeating commit period and D the always-ready duration for phase t and a fixed shift.

1. The first offer occurs at local clock D − 1. Its global commit phase is i = (t + D − 1) mod Q.
2. Launches t + kP repeat the same input and output behavior. Their commit phases advance by P modulo Q. For g = gcd(P,Q), the first Q/g such phases visit exactly the residues equal to i modulo g, once each.
3. For each commit slot, count blocked clocks up to the next 1, including zero if already ready. Group these delays by residue modulo g and sort each group. For a deadline H, count delays strictly greater than H − D using binary search. Each delay represents one launch, even if several values coincide.
4. For each possible i, record the first repeat k reaching its group's maximum delay. Compare D plus that maximum across the base row. Break ties by earliest absolute launch t + kP. Retain all tied write shifts.

The search can reuse the base grid for multiple receivers. For S shifts, projection visits S × P base cells with a binary search per cell. Finding the first maximizing repeats takes at most Q²/g probes. No table of S × lcm(P,Q) durations is needed. The existing base grid still costs S × P entries. A later reset, feedback into the array or a receiver with hidden state would invalidate this separation.

The objective matters. With commit mask `1000000` and a deadline of 97 clocks, +10 minimizes the worst time at 102 clocks but misses 22 of 84 launches. Shift +11 misses 21 and takes up to 103 clocks. These are counts over distinct phases. No arrival distribution is assumed.

## Reproduce

From the project directory with Make, C++17, Python 3.9+ and Node.js 18+ installed, run

```sh
make commit-risk-check
python3 -B examples/commit_risk.py
python3 -B examples/commit_risk.py --commit 1000000 --deadline 97
python3 -B examples/commit_risk.py --guarded --cap 5
```

The optional cap restricts eligible shifts by the steady read/write request bound. The commit wait is separate. The program lists all rows and filters both sets of winners. To refresh the five captured windows, run `python3 -B tests/commit_capture.py --write` and repeat the checks.

- The tests directly replay 2,029 C++ jobs over six configurations, including guarded collection and unequal bus periods. They check each first offer, internal pin trace, arithmetic result and visibility transition. Another 6,669 checks use synthetic durations and explicit phase enumeration to test ties, repeated masks and threshold equality.
- With a single ready bit at position zero in periods 63, 64 and 61, the grid builder uses 64 C++ runs. Projection covers 245,952 launches per shift across 64 shifts. For shift zero, stopping after 4,032 launches gives 2,094 clocks. Phase 56,512 takes 2,110 clocks, including 60 stalls. Three worst launches are replayed directly. The full 15,740,928 combinations are not independently simulated.
- The [control tests](../tests/commit_risk.cjs) check 60 captured positions and 216 deadline rows using a simulated DOM. These results describe synthetic software executions. Browser rendering, RTL equivalence and physical timing remain unverified.

[Back to ArrayScope](../README.md)
