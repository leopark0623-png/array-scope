# Spend one pause, then listen

[Offline replay](../late-feedback.html) · [C++ compiler and controller](../examples/late_feedback.cpp) · [Dataset builder](../examples/late_feedback.py) · [Independent certificate](../tests/test_late_feedback.py)

What if two memory changes happen **after** an accelerator has picked its schedule? The previous [timing study](SAMPLE_TIME.md) exposed a failure under two switches. This experiment isolates late switches at one launch and gives both designs the best schedule for their own decision rules.

| Rule | Worst excess (clocks) | Logical entries for that report pattern |
|---|---:|---:|
| Commit all three pauses after job 18 | 858 | 1 |
| Commit one, use both later reports | 732 | 46 |
| Lose job 33 duration | 750 | 22 |
| Lose elapsed time at job 39 | 858 | 5 |
| Lose both | 858 | 1 |

The 126-clock reduction (14.7%) is in worst excess over a reference. Total runtime still includes the matrix jobs. The full feedback table has 74 entries including fallbacks. The fixed design needs no later reports. Counter area, lookup energy and circuit timing remain unmeasured.

The [adaptive extension](CAUSAL_FEEDBACK.md) revisits the final pause. It also tests the two policies across all 2,112 launch phases. The fixed and job 39 comparisons below remain available on the same page.

## Reproduce

Use C++17, Make, Python 3.10+ and Node.js 18+ at the project root.

```sh
make late-feedback-check
python3 -B examples/late_feedback.py
python3 -B examples/late_feedback.py --emit > build/late-feedback.json
```

Open `late-feedback.html` locally. The test checks the embedded JSON against a fresh build. Choose **Same reports A** and **Same reports B**. Both produce 924 and 35,151 clocks, so both get pauses after jobs 20, 43 and 56. Only one benefits.

| Switch after jobs | Fixed excess | Feedback excess |
|---|---:|---:|
| 43, 44 | 850 | 336 |
| 39, 43 | 306 | 726 |

With the worst allowed error for each pair, feedback wins 604 times, ties 127 and loses 259. **Bin edge** and **One clock later** show why errors matter. At switches 23 and 30, an elapsed report of 35,199 becomes 35,200. The excess changes from 488 to 74.

## Contract

The synthetic batch starts at phase 2,017 with setup on the first of 64 INT8 matrix jobs. It uses moving memory timing through job a, stationary timing through job b and moving timing again. Enumerate all 990 pairs with 19 ≤ a < b ≤ 63. Each pause adds two clocks, exactly three pauses are required and boundaries must be distinct. The reference knows both changes and can pause after jobs 3–63. Excess is the batch duration minus this reference for the same pair.

The fixed controller can pause after jobs 19–63. Its minimax triple is (20, 40, 51). The feedback controller also pauses after job 20. It retains job 33 duration and reads elapsed clocks at completion of job 39, including the first pause. Both reports have independent integer errors from −2 through +2. Divide by 16 and round down. Each bin pair selects the remaining two pauses after jobs 40–63. This leaves one job for lookup. Missing reports use separate rows. Unrecognized keys use the no-report plan.

The C++ search enumerates the reference and delayed triples with a cached suffix after the third pause. For each key it minimizes the largest excess over every compatible switch pair. Equal scores choose the earliest triple in lexicographic order. The runtime controller receives only job completions and the two reports. The offline search has access to all futures.

## How to rule out a better schedule

Two examples suffice to rule out the earlier 588-clock target for a fixed plan. For switches (19, 20) there are 899 acceptable triples. For (28, 36) there are 140. Their intersection is empty. Even the best common schedule for these two alone reaches 624.

The Python check computes each reference with a forward set of reachable elapsed times. Separately, it carries all 14,190 delayed triples through the jobs as bit sets. A triple (x, y, z) occupies bit C(x−19, 1) + C(y−19, 2) + C(z−19, 3), where C counts combinations. Appending a pause shifts all earlier partial plans by the corresponding term. Equal end times merge by bitwise OR.

1. Intersect all sets with excess below 858. No fixed triple survives.
2. Allow a first pause x and a fixed second decision time t, with 19 ≤ x ≤ t ≤ 61. Grant the scheduler the entire exact memory history through t. The last two pauses must follow t.
3. Group futures by (min(a,t), min(b,t)). Members of a group share the same history. For each of the 946 choices of (x,t), at least one group has no common legal plan below 732. This lower bound even grants perfect knowledge of observed memory modes.
4. Replay the C++ controller over 990 × 36 report combinations, including missing values. The noisy design attains 732 with both reports present, so the lower bound is tight for this fixed decision model.

The test also compares six complete batch replays with the C++ flight simulator. The Node test exercises controls and calculations in a minimal DOM.

## Where the result stops

The 990 pairs are the design set. They do not establish performance at another phase, with an earlier switch, or under arbitrary stalls. Seven earlier-switch probes reuse previously examined cases. At (4, 12) an unseen key takes the fallback and costs **1,072** excess clocks. A variable decision time or a further decision after the second pause can change the lower bound. These results are from a synthetic model and provide no RTL or physical timing evidence.
