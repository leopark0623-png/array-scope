# A stalled response can hide a broken arbiter

[ArrayScope](../README.md) · [Open the replay](../return-lane.html) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

How can a faulty controller return the right six numbers in exactly the right time? A receiver can miss a change to the selected bus while it is stalled. This experiment makes the selection observable before acceptance and checks it separately from the arithmetic.

## Reproduce

Extract the ZIP and open `return-lane.html` locally. Select **First fault**, then **First disputed grant**. Choose **Rotate** to follow the same requests under round robin. The second chart covers 64 spill delays and four rotations of the ready mask. It uses saved C++ results and works offline.

With Make, a C++17 compiler, Python 3 and Node.js, run from the project directory.

```sh
make lane-check
python3 -B -m unittest discover -s tests -p test_return_lane.py -v
python3 -B - <<'PY'
from examples.return_lane import MODES, replay
for mode in MODES:
    job = replay(mode)
    print(mode, job['cycles'], job['bytes']['R'], job['c'])
PY
```

The [driver](../examples/return_lane.py) supplies synthetic signed operands. Each 3 × 12 by 12 × 2 multiply uses three depth-four passes, dual panel ports, five input slots and ten posted slots with retention. The 140-byte data budget includes 20 bytes of input panels and 120 bytes of response storage. There is no dedicated space for local partial sums. Requests and mesh steps are always enabled. Panel latency is one. Spill latency is eleven. The receiver accepts at clocks 3, 7, 11 and so on, counting from zero.

## One failure, two detection times

| Clock | Ready | Panel | Spill | Spill-first mux | Lock removed |
|---:|---:|---|---|---|---|
| 36 | 0 | P1 | — | P1 | P1 |
| 37 | 0 | P1 | S0 | P1 | S0 |
| 38 | 0 | P1 | S0 | P1 | S0 |
| 39 | 1 | P1 | S0 | P1 | S0 |

P1 owns the bus at 36. Even a higher-priority rival must wait. The [mutation test](../examples/lane_mutation.py) compiles a temporary copy without the stall lock. The [bus monitor](../verify/return_lane.py) detects a source change at 37. The panel handshake first differs at 39. Both executions take 157 clocks and produce the same row-major result `[-55504, 3052, -44434, 2314, -12372, 552]`. Checking only completion time and the output would miss the failure.

## Fewer return lanes can mean fewer reloads

| Response policy | Modeled clocks | Partial-sum reload bytes |
|---|---:|---:|
| Separate lanes | 145 | 40 |
| Panel first | 97 | 16 |
| Round robin | 74 | 0 |
| Spill first | 157 | 40 |

With separate lanes, stores for output pairs 0 and 2 finish at 39 and 43. Only the latest completed pair is retained. Pair 0 is gone when the merge requests it at 45. Round robin sends P1, S0 and P2 at 39, 43 and 47. Pair 0 is still resident at 49. At 52 the next pair is resident too. At 55 the third pair forwards directly on its completion edge. The final pass also avoids all reloads. See [store ordering and retention](POSTED.md).

This case was selected to illustrate timing sensitivity. Across 256 delay and phase combinations, round robin was faster than separate lanes in **16**, tied in **192** and slower in **48**. Decreasing the delay from eleven to nine at the same phase changes the comparison to 133 versus 125 clocks. These are deterministic model results on one shape. They do not predict a general speedup.

## Contract and verification

Append `--lane rr`, [`--lane rr-all`](TURNS.md), `--lane panel` or `--lane spill` after the posted options. For example, use `build/split-k --refill dual --queue 5 1 0001 --posted retain 10 11 0001 --lane rr` with the [split-K input format](SPLIT_K.md). Both queues must use the same ready string. Omitting the flag preserves independent lanes and the existing trace format.

- Each source presents the lowest eligible (due clock, issue ID). A positive delay prevents a newly issued request from displacing a held one. An acknowledgement occupies one response opportunity even if it carries no data.
- While stalled, hold the owner. A contested acceptance gives the next tie to the other source in round-robin mode. Uncontested transfers leave priority unchanged under `rr`. Under `rr-all` every transfer gives preference to the other source. A continuously waiting source can lose at most one service opportunity before its turn. Fixed priorities lack that bound.
- Reset cancels selection, restores initial panel preference for round robin and consumes the edge. Unreturned panels drain without installation. Earlier writes can still commit under the usual address hazards. Both sources share the lane during drain.
- With tracing enabled, `lane` records `[clock, panel ID, spill ID, panel selected, ready]` on queue or drain clocks with an eligible response. Missing IDs are −1. Outside these windows, only spill responses are possible and `returns` records them. The scalar `contests` counts accepted transfers with both sources eligible.
- The [Python calendar](../verify/posted.py) reserves panel service clocks before scheduling spill completions. Prefix dots check values independently of the C++ memory. The bus monitor reconstructs eligibility from accepted requests. The regression compares 1,024 uninterrupted runs and replays a reset at every edge of the three shared schedules above. All 328 replays finish with the original product, including 92 contested drain transfers.

This sweep uses one tile and one reset per replay. The [repeated-reset study](RESET_TRAIN.md) also interrupts the drain. It charges data storage only. Selector logic, tags, routing, clock frequency, power and physical memory timing remain unmeasured. These checks exercise software models. RTL equivalence is still open.
