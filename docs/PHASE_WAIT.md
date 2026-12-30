# When should a bank request wait?

[Timing explorer](../retry-modes.html#experiment) · [Original reversal](RETRY_MODES.md) · [Source](../src/stream.hpp) · [ArrayScope](../README.md)

A memory slot can be free at exactly the wrong time. The experiment gives a controller a predicted slow phase in a repeating 64-clock latency table. It can skip an eligible issue for one clock. What happens when that prediction misses by one?

## Two replays

Extract the project ZIP and open `retry-modes.html` locally. Select **Try a one-clock wait**. The two strips share an absolute clock scale. Select a grant to see its issue phase and acceptance time.

- **Save 156 clocks** uses registered slot reuse, READY always high, slow phase 35 and delay 64. Request 5 would issue at 163. Immediate service puts requests 5–8 at 163, 227, 291 and 355, all slow. Waiting once makes those times 164, 188, 212 and 236. The result commits at 451 instead of 607. Four avoided 40-clock penalties minus one wait save 159 clocks at response 8. Output and load alignment absorb three of them.
- **Lose 278 clocks** uses direct reuse, slow phase 51 and delay 63. Predicting phase 50 blocks request 2 at 114 and sends it at 115, exactly on the slow phase. Its response at 178 is again on phase 50. Six waits at 114, 178, 242, 562, 626 and 690 send six requests into slow service. The commit moves from 481 to 759. Change the prediction to **Exact** to see 445 on that same job.

The examples use different inputs to the timing model. Compare each against its own immediate schedule. The signed matrix operands stay fixed.

## Sweep

Each row covers 8 repeating [READY masks](RETRY_MODES.md) × 40 slow delays (25 through 64) × 64 phases × 2 slot feedback modes. Baseline latency is 24. All comparisons include waits, output stores and the final commit handshake. Times are zero-based edge indices. A negative change means earlier completion.

| Predicted phase | Earlier | Same | Later | Total waits | Commit change in clocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exact | 7,733 | 33,227 | 0 | 9,850 | −240 to 0 |
| One early | 87 | 33,379 | 7,494 | 9,583 | −34 to +278 |
| One late | 261 | 37,392 | 3,307 | 9,763 | −118 to +126 |

These are counts over a finite synthetic grid. No distribution of prediction errors is assumed.

## Policy and bound

The [flight model](../src/main.cpp) accepts `--avoid-phase 0` through `--avoid-phase 63` with a fixed 64-entry latency table, two response resets, elastic returns, no scripted stalls and `--refill-after all`. Omit it for immediate issue. The [gate](../src/stream.hpp) runs only on the third launch, after discarding both old replies. It leaves an offered response intact under backpressure. It can delay a same-edge refill without delaying the accepted reply. The JSON records the configured phase and every `deferred_issues` clock. The gate uses the absolute clock and one supplied phase. Prediction itself is outside the model.

For this single outstanding live request, let t be the earliest legal issue clock. The offline reference minimizes issue time plus latency over all starts at or after t. It stops searching when even a 24-clock service cannot beat the first candidate.

- At a normal phase, issuing now attains the lower bound t + 24.
- At the single slow phase, immediate service takes at least 25 clocks. The next phase always takes 24. Waiting one clock therefore attains t + 25, including a tie at delay 25.

The first READY edge at or after a due time is monotone in that due time. An earlier acceptance leaves every later issue option available. With this fixed tile order and no prefetch space, the drain, stores, reads and commit also take the next available edges. Induction gives the earliest commit under arbitrary nonnegative issue waits after the two cancellations. The exact gate matches this bound in all 40,960 cases. The claim excludes multiple slow phases, reordered work, concurrent live requests and changes to the launch or feedback policy.

## Reproduce

Use C++17, Make, Python 3.9+ and Node.js 18+. From the project directory run

```sh
make phase-wait-check
printf '1 63 51 50\n' | build/phase-wait
```

The [batch probe](../tests/phase_wait.cpp) reads READY, delay, true phase and predicted phase (−1 disables gating). It prints direct then registered results, each with commit, 15 issues, 15 acceptances and any wait clocks. The first line starts with 759. For a full CLI trace and independent calendar check run

```sh
python3 -B - <<'PY'
from examples.phase_wait import MATRIX, d
latency = [24]*64
latency[51] = 63
run = d.replay('1',latency,14,28,'all',MATRIX,avoid=50)
print(run['deferred_issues'],run['transaction'])
PY
```

- The [event reference](../examples/phase_wait.py) computes both cancelled due times from grants 13 and 27. After their discards, the four snake tiles take 4, 4, 3 and 4 live packets. The first tile has one drain edge. Each result word uses a write edge at residue 2 modulo 3. The next tiles need 1, 1 and 2 even-clock reads respectively. Commit uses an odd clock. The script checks every grant, acceptance, wait and commit against C++ for 163,840 runs. C++ checks every result matrix.
- At both delay endpoints the [full replay](../examples/double_reset.py) additionally checks 8,192 traces edge by edge, including lane payloads, resets, old replies and held transfers. [Tests](../tests/test_phase_wait.py) cover other shapes up to 4 × 4, malformed options and corrupted traces. Those shapes are outside the performance table.
- The [Node test](../tests/retry_modes.cjs) exercises the controls with a mock DOM and compares the browser calculation with all 163,840 C++ timelines. It does not check browser layout.

The comparison measures simulated clock counts. It excludes predictor cost, physical timing, RTL equivalence and energy.
