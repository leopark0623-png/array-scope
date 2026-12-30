# Is a bank probe worth a skipped wait?

[Open the experiment](../phase-drift.html#probe) · [Recovery baseline](PHASE_DRIFT.md) · [Source](../src/stream.hpp) · [ArrayScope](../README.md)

A controller that always avoids a slow phase may never see it become fast. This experiment spends one predicted wait on a real request to learn whether that prediction still holds. The probe can accelerate the job or put an entire slow service interval on its critical path.

## Try a paired decision

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), open `phase-drift.html`, select **Price a probe**, then **8 saved or 40 lost**. The signed 3×3 job starts with a correct hint of 27. The bank either stays unchanged or moves its slow phase from 27 to 26 at clock 100. Normal service takes 24 clocks, slow service takes 64, READY repeats 011 and reuse is direct.

| Restart policy | Stationary commit | Changed commit | Worst regret |
| --- | ---: | ---: | ---: |
| Never override | 531 | 531 | 8 |
| Override first wait at 155 | 571 | 523 | 40 |
| Override second wait at 475 | 571 | 529 | 40 |

The first live request at 91 uses the original service table in both worlds. At 155, the controller has identical evidence. If it issues immediately, a changed bank replies at 179. A stationary bank first offers at 219 and transfers at 220. The slower path costs 40 commit clocks after downstream alignment. A probe does not add a packet. It changes the issue time and therefore which latency the existing packet encounters.

Let *q* be the assumed probability of the changed world. The three expected commit indices are 531, 571 − 48*q* and 571 − 42*q*. The first probe beats waiting only for **q > 5/6**. Move the slider from 83% to 84% to see the choice change. The slider never feeds the controller. For each world, regret is the excess over the fastest of the three policies in that world. If only worst-case regret matters, never probing wins this pair. This comparison is limited to these three deterministic choices.

Select **Try the second wait** for a different result. With a change at 100 from phase 11 to 10 and a slow delay of 63, the commits in the changed world are 495, 495 and 489. Both probes cost 36 clocks in the stationary control. The second probe now wins at 100%.

## A probe can miss a change

Select **Hidden by READY**. At clock 394 the first override issues on phase 10. A change to phase 9 at 300 gives first VALID at 418. The stationary bank gives first VALID at 419. READY is low at 418, so both transfers occur at 419. Acceptance and READY history cannot distinguish these cases. Select **First VALID** to see the difference. The changed run records a conflict at 419 even though the commit remains at 451. Detection and speedup are separate outcomes.

## Results across the grid

The [sweep](../examples/phase_probe.py) uses eight READY patterns, slow delays 25, 32, 63 and 64, all 64 initial phases and both reuse settings. Each of the 4,096 stationary jobs has ten changed counterparts, covering five change clocks (100, 188, 203, 300 and 398) and both adjacent directions. The stationary change is scheduled at 9,999 and every run must finish before then.

The table uses acceptance plus READY and same-edge evidence. All differences are against Restart without an override. Unused opportunities count as ties. Extra slow requests and avoided waits are net changes across a row.

| Bank | Probe | Used | Earlier | Later | Extra slow requests | Waits avoided | Extra commit clocks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stationary | First | 283 | 0 | 253 | 283 | 222 | 8,062 |
| Stationary | Second | 52 | 0 | 48 | 52 | 39 | 1,566 |
| Changed | First | 2,996 | 529 | 1,950 | 1,854 | 2,779 | 57,596 |
| Changed | Second | 660 | 180 | 420 | 335 | 660 | 11,292 |

The unconditional first probe is a poor default on this grid. Fewer waits did not offset the cost of more slow requests. A late probe is triggered less often, so the totals alone cannot establish that it makes better decisions when used.

For a separate diagnostic, pair runs whose original issue and transfer clocks match and whose first wait occurs at or after the change. With the VALID sensor, also require matching first-offer clocks. These filters use hindsight only for analysis. For same-edge acceptance there were 344 eligible first probes. Of these, 343 separated the histories, 106 finished earlier in the changed world and 12 finished later. The net cost was 150 clocks in the changed runs. In 67 cases a changed job improved while its stationary counterpart slowed. The paired subset reuses some stationary controls. Never add these counts to the full grid.

## Reproduce and audit

Use Make, a C++17 compiler, Python 3 and Node.js from the project root.

```sh
make phase-probe-check
printf '011 64 27 27 100 -1\n011 64 27 27 9999 1\n' | build/phase-wait accept 0 restart 1
```

The final batch argument selects inspection with no override (0), first (1) or second (2). Each input row gives READY, delay, initial phase, hint, change clock and signed displacement. Read the first line of each direct/registered pair. The [probe](../tests/phase_wait.cpp) reports commit, 15 issue clocks, 15 acceptance clocks, 15 masks, conflict count and conflict edges, probe clock (−1 if unused), 15 first VALID clocks and remaining wait edges.

For a full [flight trace](../examples/double_reset.py), append `--probe-wait 1` or `--probe-wait 2` to a [restart command](PHASE_DRIFT.md#reproduce). Omit it to preserve the original behavior. The JSON field `probe_wait` records ordinal and clock. The counter advances only when an eligible live grant would actually be blocked. Adjacent waits count separately. The override is spent once per job, even if a contradiction resets the candidate set.

The checker compares 540,672 C++ event histories with Python across three policies, two sensors and two update timings. It checks the selected issue and the entire prior packet history against the no-probe schedule, including accepted evidence on the decision edge. A subset of 4,608 full traces also checks bank data, resets and signed arithmetic. [Directed tests](../tests/test_phase_probe.py) include missing opportunities, wraparound, corrupted markers and held replies. [Node tests](../tests/phase_drift.cjs) compare all selectable cases and exercise the controls with a mock DOM. Physical layout, HDL timing and device performance are outside these tests. The probabilities are hypothetical and the finite synthetic grid is not a workload distribution.
