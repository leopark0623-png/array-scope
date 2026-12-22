# Learning when to wait

[Clock viewer](../predict.html) · [504 comparisons](../examples/predict.csv) · [Offline optimum](LAUNCH.md)

A scheduler can see the time since a read was issued once the receiver accepts it. Can this observation tell the scheduler when to issue the next read? The difficult part is that measured delay includes time spent waiting for the receiver. A slow transfer can come from a fast memory.

## A counterexample in three edges

Open case **404** at clock 16. Each read spends exactly one clock in flight. The receiver accepts transfers only on the first two edges of each four-clock period.

1. The read issued at 6 was due at 7. It transferred at 9, so the even estimate is three.
2. A read issued at 15 transfers at 16. This updates the odd estimate to one before the decision. The controller predicts that waiting one clock and then spending one in flight will beat three.
3. Immediate issue at 16 transfers at 17. The deferred launch at 17 is due at 18, when the receiver is blocked. It transfers at 20. Later address reuse shifts too, and the job takes **39 clocks instead of 36**.

The predictor sees only completed live reads. The viewer shows the estimate available at the decision edge. The offline bar provides a benchmark with full knowledge of future flight and readiness.

## Rule and storage

[The C++ controller](../src/stream.hpp) starts cold. When a live wire reply transfers, use the local reservation's issue clock to index the even or odd entry. Store the elapsed clocks, clipped to seven. A younger reply can train before an older one collects. A held reply trains once at acceptance. Dropped responses never train. Reset clears both entries, the pending grant and the probe counter.

On an eligible edge with both samples known, wait if the current estimate exceeds the other estimate by at least two. The next eligible request must issue, even if the comparison reverses. **Feedback** uses this rule directly. **Probe** issues on every fourth proposed wait, counting only unforced candidates within the generation. Sampling the avoided phase occasionally can refresh an old estimate. It can also send a read into a slow phase.

Two three-bit entries use zero for unknown. With the forced-grant flag the decision state needs **seven bits**. Probe adds a two-bit counter, for **nine bits** total. This is a logical storage estimate. It assumes the clock parity, enable signal, eligibility, reservation timestamps and accepted slot are already available. A design without timestamps would need extra tracking, for example a three-bit saturating age, an issue parity bit and a training-enable bit per occupied slot. The estimate excludes arithmetic, control wiring, logging and the replay limit. There is no synthesis, frequency or power result.

## Reproduce

Run from the project directory and open the extracted `predict.html` in a browser. Use **Next wait or probe** to compare decisions on the same absolute clock.

```sh
make all
python3 -B examples/predict_study.py --capture 404 immediate > immediate.json
python3 -B examples/predict_study.py --capture 404 feedback > feedback.json
python3 -B examples/predict_study.py --capture 463 probe > probe.json
python3 -B examples/predict_study.py --capture 492 offline > offline.json
python3 -B examples/predict_study.py --check
python3 -B -m unittest discover -s tests -p test_prediction.py -v
node tests/predict.cjs
```

[The generator](../examples/predict_study.py) uses identical signed inputs, reset history, priority and ready masks for all four policies. Prediction is enabled one clock after the specified reset, so the cancelled traffic is fixed. The driver checks the common prelude, slot ownership, PE prefixes, stores and signed answer. It runs the [exact search](../verify/launch.py) separately, checks the minimum against a C++ replay and replays each online decision list manually. The complete JSON must match after removing the two policy settings.

The [independent checker](../verify/prediction.py) matches issue and take events by physical tag and slot. It updates the decision state at the transfer edge. The [residency checker](../verify/residency.py) separately validates which edges were eligible. [Prefix tests](../tests/test_prediction.py) change future delays and backpressure at each of 22 cut points under both policies. All wire events, decisions and trace records before each cut must remain identical.

## Results and scope

Cases 0–431 repeat the [eight-term grid](LAUNCH.md). Cases 432–503 use 32 terms, rotating priority, two keys and a two-clock guard. Each of two alternating flight patterns and three masks has one stable run and eleven runs with a phase reversal. The reversal starts at offsets 20 through 60 in steps of four. At clock 64 the pattern repeats from its original phase. The predictor receives no reversal signal. CSV field `flip` is zero for stable runs. `holds` and `probe_holds` count deliberate waits. `probes` counts overridden waits.

| Controller | Faster than immediate | Tied | Slower | Total clocks | Matched offline minimum |
|---|---:|---:|---:|---:|---:|
| Feedback | 240 | 204 | 60 | 22,669 | 246 |
| Probe | 204 | 231 | 69 | 23,119 | 175 |

Immediate issue takes 23,779 clocks across these jobs. The offline minimum totals 20,637. These totals weight every job once and include reload, store and commit. The mix of synthetic patterns determines the totals.

| Case | Immediate | Feedback | Probe | Offline | Observation |
|---|---:|---:|---:|---:|---|
| 492 | 147 | 107 | 116 | 104 | Largest absolute Feedback saving |
| 262 | 29 | 37 | 37 | 25 | Largest relative penalty for both controllers |
| 463 | 111 | 117 | 100 | 91 | Probing saves 17 clocks over Feedback |
| 480 | 115 | 85 | 111 | 83 | A single probe costs 26 clocks versus Feedback |
| 448 | 99 | 105 | 109 | 85 | Largest absolute Probe loss versus immediate |

In the 66 phase-changing jobs, Feedback improves 51, ties seven and loses eight. Neither online controller reaches the optimum on any of those 66. Probe beats Feedback in 12 of 504 jobs and loses in 159. Six constant-flight jobs regress because observed transfer delay includes backpressure. Immediate issue remains the default. These experiments cover a single output, one tag and one bank round per term. They provide cycle counts for this deterministic simulator only.
