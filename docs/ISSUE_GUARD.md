# When should the second read wait?

[ArrayScope](../README.md) · [Offline filters](../duplex.html#guard) · [Experiment](../examples/issue_guard.py) · [Tests](../tests/test_issue_guard.py)

A controller with two tags can issue B while A is outstanding. A reset can make both replies useless. Waiting avoids some obsolete traffic but can miss a rare opening on the [shared port](SETUP_PORT.md). This experiment places a limit on the **extra recovery time for the same input**.

![The tuned and guarded policies both peak at 37 clocks. Only the guarded policy avoids all 183 violations.](../examples/guard.svg)

## Reproduce

With a C++17 compiler, Make, Python 3 and Node.js, run these commands from the project directory.

```sh
make issue-guard-check
python3 -B examples/issue_guard.py --case 8 4 00111 4 8
python3 -B examples/issue_guard.py --case 8 4 00101 1 5
make issue-guard-sweep
```

The quick target checks policy selection, witness replays, invalid inputs and the viewer. The sweep rebuilds the comparison in memory, checks the saved data and can take several minutes. To refresh both artifacts after changing the model, run `python3 -B examples/issue_guard.py --write` and then `node tests/issue_guard.cjs --write`.

Extract the project ZIP and open [duplex.html](../duplex.html#guard) locally. Filter by latency or service mask. The replay commands update to show the largest and smallest candidate penalties in the selection. Each command takes A delay, B delay, repeating mask and two absolute reset clocks. It prints the candidate and chosen settings and replays the eager, candidate and single-tag paths.

## Matched comparison

Use the existing C++ round-robin setup port with spill drain and the [synthetic replacement job](../examples/fetch.py). The final scalar is −128 × 127 = −16,256. Recovery spans the clocks after the second reset through publication. Each case uses the same inputs, clock origin, masks and reset sequence across policies.

* **Eager** uses two tags. Issue B as soon as possible after A.
* **Tuned** waits until A's issue clock plus H or the clock after an accepted reply, whichever comes first. Even a stale reply can unlock issue. A free tag and a grant are still required. H = 1 denotes eager issue.
* **Guarded** uses one offline decision for a complete latency pair and mask. If any checked reset pair would exceed the limit, use eager issue for every reset pair in that configuration.
* **Single** has one tag. It cannot issue B until A's tag is released.

A stale reply belongs to an earlier generation when it transfers. A cancelled read belongs to an earlier generation even if the reply arrived before reset. Idle counts open setup slots without eligible demand. All three counters cover the entire run, including work before the final reset.

## Selecting a timeout

1. Use A and B delays in {1, 2, 4, 8}. The first reset is at 1–4 and the second follows 1–5 clocks later. This gives 20 reset pairs for each latency pair and mask.
2. For each latency pair try H = 1 through 8 on masks `1`, `01`, `101` and `1001`. Discard settings with any paired penalty above three clocks. This illustrative budget equals the largest gap between openings across those calibration masks. Minimize total stale replies, then cancelled reads, then total recovery clocks, then H.
3. Freeze the resulting table. Evaluate it on every nonconstant five-bit mask, including rotations because reset clocks are absolute. These 30 masks are separate from timeout selection. The guard **does** inspect the target mask using the Python reference for all 20 reset pairs before C++ replay. It never chooses based on which reset pair actually occurs.

| A delay / B delay | 1 | 2 | 4 | 8 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 1 | 1 |
| 2 | 2 | 2 | 1 | 1 |
| 4 | 4 | 3 | 1 | 1 |
| 8 | 1 | 1 | 4 | 4 |

## Results across 9,600 synthetic inputs

| Policy | Mean clocks | Peak | Max extra clocks | Over +3 | Stale replies | Cancelled reads | Idle |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Eager | 20.38 | 37 | 0 | 0 | 13,049 | 15,120 | 12,197 |
| Tuned | 20.49 | 37 | 5 | 183 | 12,003 | 14,004 | 14,998 |
| Guarded | 20.42 | 37 | 3 | 0 | 12,420 | 14,421 | 13,934 |
| Single | 22.60 | 46 | 15 | 2,909 | 9,089 | 10,972 | 31,144 |

The guard rejected 49 of 480 configurations. Compared with eager issue, it saved 629 stale replies (4.82%) at a cost of 399 recovery clocks in aggregate. Choosing one tag reduced stale traffic further but pushed peak recovery to 46 clocks. These are tag counts and simulated clocks. No physical area, power or timing was measured.

### Why the same timeout can win or lose

With delays 8 and 4 the table selects H = 4.

* **Mask 00111, resets 4 and 8.** Eager issue sends B at 3. Its discarded reply at 7 makes a tag available for the final job at 9. Waiting instead permits another A at 7, so both tags are occupied after reset at 8. Final A slips to 13. Recovery rises from 17 to 22 clocks. The guard rejects this timeout.
* **Mask 00101, resets 1 and 5.** Waiting suppresses B at 4, leaving room for the next A at 7 instead of 12. Recovery falls from 26 to 21 clocks. The guard accepts this timeout.

### Where the limit breaks

The input envelope matters. For delays 2 and 2 and mask 01011, H = 2 passes the 20 checked pairs. Resets at 1 and 9 lie outside that envelope. C++ replay gives **14 clocks eager and 19 tuned**. The regression retains this counterexample. Run `python3 -B -m unittest discover -s tests -p test_issue_guard.py -k returns_before_reset` to reproduce it. The case command rejects unsupported reset pairs. Use the policy only for the stated workload, reset envelope and fixed mask phase.

The sweep checks 10,240 calibration runs and 22,800 evaluation runs against the Python model, trace audit, arithmetic and recovery bounds. It reuses identical eager results and selects the guarded outcome from the two checked traces. The offline decision adds no modeled clock or hardware. The comparison does not establish a bound for arbitrary reset streams, variable latency or concurrent spill returns.
