# How few timestamps locate the first faster response?

[Try the recorder](../latency-order.html#capture) · [Timing model](LATENCY_ORDER.md) · [Back to ArrayScope](../README.md)

A final commit time hides intermediate reversals. Here the diagnostic question is narrower. **At which live grant, if any, does registered slot feedback first produce an earlier acceptance than direct feedback?** The two jobs run separately with a common clock origin. This is a comparison between runs, not a claim that packets overtake each other inside one run.

## Reproduce the ambiguity

Extract the project ZIP and open `latency-order.html` locally. Choose **Try the recorder**, then **5-bit collision**. The panel records every grant. Select **Show conflicting run** to switch from phase 35 to 59. The displayed readings stay identical. The answer could be grant 3 or grant 4. Select **60-bit plan** to distinguish them. Toggle columns to remove information. The counter starts at zero in each run and wraps at the selected width.

The lower panel covers 40 choices of slow delay (25 through 64) and 64 positions of that delay in a repeating bank table. All other entries are 24 clocks. Both runs drain the cancelled replies. Return READY stays high. All 2,560 pairs share the [same signed 3 × 3 inputs](../examples/order_replay.py), four tiles, two resets after launch, and fifteen live grants. The upper panel retains its original 130 comparisons.

## Run from source

Use Make, a C++17 compiler, Python 3.9+ and Node.js 18+ from the project root.

```sh
make retry-capture-check
printf '60 17 6 8275\n' | build/retry-sample
python3 -B examples/retry_capture_scan.py --decode 001011100011111001001101000011001100100100111011101011011111
```

The [C++ runner](../tests/retry_sample.cpp) reads slow delay, phase, sample width and decimal selection mask. Bit zero selects grant 1. Mask 8275 selects grants **1, 2, 5, 7 and 14**. Each output line contains the direct run's selected readings in grant order, then the registered run's readings. Each field starts with the most significant retained bit. The example resolves to grant 7. Label zero means no earlier response. The decoder reports unknown for an absent word. The generic [lookup routine](../retry_capture.py) returns all compatible labels for an ambiguous word.

Run `python3 -B examples/retry_capture_scan.py --write` after rebuilding the executables to refresh the lower panel. The decoder reads the embedded observations and uses no delay or phase input. The model and lookup assume a known workload. They cannot reject every unsupported job that happens to have a matching word.

## What the recorder costs

| Uniform low bits per timestamp | Selected response ordinals | Payload for two runs | Ambiguous pairs |
| ---: | --- | ---: | ---: |
| 5 | All 15 | 150 bits | 8 |
| 6 | Last 14 | 168 bits | 64 |
| 6 | All 15 | 180 bits | 0 |
| 6 | First 14 | 168 bits | 0 |
| 6 | 1, 2, 5, 7, 14 | 60 bits | 0 |

Each run now retains 30 timestamp bits instead of 90. There are 540 different sparse words. Several phases can map to the same word when they imply the same answer. Only the timestamp payload is counted. Counters, trigger alignment, ordinal tracking, configuration, the host decoder and the full verification trace cost extra. The C++ runner serializes logical bits as text. These are model results without hardware synthesis.

## Why five positions and six bits are necessary here

The [search](../retry_capture.py) first groups scenarios by their complete vectors of low bits. Two different answers sharing one vector make that width infeasible. For every remaining pair of vectors with different answers it collects the positions that differ. A valid selection must intersect every such set. Removing redundant supersets and trying subsets in increasing size yields a minimum, with ties broken by ordinal order.

Two independent checks give lower bounds for this catalog and encoding.

1. At slow delay 56, phases 35 and 59 produce identical low five bits at all fifteen positions in both runs. Their answers differ. This also rules out every smaller width.
2. Each row below is a pair of scenarios with different answers. Full acceptance clocks differ **only** at the listed positions. These five sets are disjoint, so even an unbounded counter needs at least five positions. A contiguous window must start at 1 and reach at least 14.

| Scenario A (delay, phase) | Scenario B | Differing positions |
| --- | --- | --- |
| (26, 11) | (26, 51) | 1 |
| (25, 11) | (26, 11) | 2, 3, 4 |
| (28, 33) | (28, 57) | 5, 10 |
| (27, 17) | (27, 41) | 7 |
| (33, 27) | (47, 13) | 14, 15 |

The construction meets both bounds. It is optimal only for a common fixed subset and a common low-bit width across the two runs. Adaptive triggers, different widths per position, other data and other masks can change the answer. In particular, training only on delay 60 suggests a four-position, three-bit plan that fails on the wider catalog.

## Checks and limits

The [scan](../examples/retry_capture_scan.py) rebuilds both full C++ traces for every case. The Python calendar checks each edge, the signed matrix, and the tile, step and lane identities of corresponding grants. Separately, a passive C++ callback sees only the clock at each accepted third-generation bank packet. The scan compares its serialized readings with the full traces for three configurations. The lookup never receives an absolute issue time, a payload or a phase pin.

The [independent tests](../tests/test_retry_capture.py) reproduce the witnesses directly, check reduced searches against brute force and reject malformed inputs. They also show why aligning both traces on commit can fail. At delay 60, phases 0 and 51 have identical acceptance ages relative to their respective commits but different answers. A shared reset origin matters. Missing or extra packets invalidate the expected count. A lost event replaced by a duplicate could still shift ordinals undetected. This method assumes correct event identity.
