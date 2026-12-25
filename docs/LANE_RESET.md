# The first offer after reset

[ArrayScope](../README.md) · [Offline replay](../return-lane.html#release) · [Sweep data](../examples/lane-reset.csv)

Both runs finish in **58 clocks** with the correct dot product **−9**. Yet a single omitted assignment reverses the first two transfers after reset. The bus monitor can identify the error two clocks before either response moves.

![Reference and injected C++ runs hold different replies at clock 17 and transfer them at clock 19](../examples/lane-reset.svg)

## Step through the failure

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `return-lane.html` locally. In **Can a reset hide a wrong grant?**, select 16 and use the two jump buttons. The plot replays saved C++ traces. Clock numbers start at zero.

The synthetic job multiplies [2, −3, 4] by the column [7, 5, −2] in depth-one passes. Two panel slots, one retained spill slot and local storage share a 26-byte model budget. Both response delays are one clock. The receiver repeats `010`, so it can take a reply at clocks 13, 16, 19 and 22 unless reset intervenes.

| Clock | Reference | Injected fault |
|---|---|---|
| 14–15 | Spill S0 waits. Panel P0 joins at 15 and cannot displace it. | Same |
| 16 | Reset suppresses transfer, clears the hold and restores panel priority. | Reset leaves the old selection in place. |
| 17–18 | Both are due. P0 is selected while ready is low. | S0 is selected while ready is low. |
| 19 | Take P0 during drain. | Take stale S0. |
| 22 | Retire stale S0. | Take P0 during drain. |

Move reset to 15 and the first wrong offer transfers immediately at 16. Move reset to 17 and the original spill has already transferred. With reset off, the spill keeps the lane through clock 16. The last two cases match the reference throughout the run.

## What the monitor checks

The [C++ arbiter](../src/posted.hpp) already clears the hold correctly. The [experiment](../examples/lane_reset.py) removes that assignment in a temporary build. It leaves the priority reset intact. The old bus checker enforced fairness, so it could accept either first winner as long as the loser got the next turn. A separate full event comparison still caught the example at clock 19.

The [revised monitor](../verify/return_lane.py) reconstructs due replies from accepted commands and configured delays. It starts with panel preference, preserves a stalled choice and rotates preference only on a transfer with both sources eligible. A reset clears the selection but accepted requests still need a response. This requires tracking the outstanding panel requests separately from buffered replies that reset can discard.

The checker also tests drain restrictions, panel slot occupancy, installation and stalled panel data stability. It observes the selected source inside the model. A capture containing only accepted transfers cannot expose clock 17. The full Python reference checks arithmetic separately.

## Reproduce

From the project directory with Make, C++17, Python 3 and Node.js, run the following commands.

```sh
make release-check
make release-sweep
make lane-check
```

The quick check builds the negative control, checks the four replays, tests [protocol errors and consecutive resets](../tests/test_lane_reset.py) and checks the [controls and SVG](../tests/lane_reset.cjs) in Node. The sweep compares a fresh run with the saved CSV. The last command covers the [original stall experiment](RETURN_LANE.md).

For each mask period, enumerate every phase with exactly one ready clock, panel delays 1–4 and spill delays 1–16. In each reference run, find the first contested spill transfer immediately preceded by a stalled spill offer. Reset on that transfer clock. All 201 qualifying resets expose both candidates on the following edge. The monitor rejects the injected model on that edge in every case.

| Period | Baselines | Qualifying resets | Detected | Same dot and clocks | Earliest reset |
|---|---:|---:|---:|---:|---:|
| 2 | 128 | 16 | 16 | 8 | 16 |
| 3 | 192 | 36 | 36 | 21 | 16 |
| 4 | 256 | 64 | 64 | 60 | 22 |
| 5 | 320 | 85 | 85 | 85 | 21 |
| Total | 896 | 201 | 201 | 174 | 16 |

For an optional comparison in a standalone Git clone with the prior commit available, run this after building the model. The prior monitor accepts all 201 faulty traces.

```sh
git show af642e15f49963e41693cd79a6de6c9a011c7ae3:verify/return_lane.py > build/prior_lane.py
python3 -B - <<'PY'
from tempfile import TemporaryDirectory
from examples.lane_reset import build, sweep
from build.prior_lane import audit

def check_previous(job, opts):
    audit(job, opts['queue'], opts['posted'], 'rr')

with TemporaryDirectory() as work:
    rows = list(sweep(build(work), check_previous))
    print(sum(r['detected'] for r in rows), 'faulty traces passed the previous monitor')
PY
```

These are 201 exposures of one deliberate fault in a bounded software simulation. Clock 16 is the earliest triggering reset under this selection rule and search grid. The experiment gives no general fault coverage estimate, RTL timing or physical measurements.
