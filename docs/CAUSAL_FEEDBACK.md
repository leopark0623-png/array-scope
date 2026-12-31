# The last pause and a causal lower bound

[Run the five-case proof](../late-feedback.html#proof) · [C++ controller](../examples/late_feedback.cpp) · [Independent Python tests](../tests/test_causal_feedback.py) · [Original decision model](LATE_FEEDBACK.md)

Can a controller that keeps listening beat the 732-clock limit for a fixed second decision? At phase 2,017, it can reach **710 clocks of worst excess**. Five futures show that even a controller with perfect access to every past and current memory mode cannot guarantee 709. The bound applies to the specific workload and pause budget below.

## Run the experiment

Use C++17, Make, Python 3.10+ and Node.js 18+ from the project root.

```sh
make late-feedback-check
python3 -B - <<'PY' | build/late-feedback --audit
from examples.late_feedback import source, table, stationary
print(source((table(), stationary())), end='')
PY
```

Each audit line gives the set name, number of batches, wins, ties, losses and batches with at least one unrecognized key. It ends with two groups of four numbers, first for the job 39 policy and then for the adaptive policy. Each group gives peak excess, launch phase and the two switch boundaries of a witness.

Open the extracted `late-feedback.html` locally. Select **Same reports B**. The job 47 reading moves the last pause from 56 to 50, reducing excess from 726 to 460 clocks. Set **Extra reading error** to **Missing** and the original schedule returns. Then select **Extra read costs 124**. The job 39 plan wins that batch, 444 to 568.

## What the controller knows

A batch has 64 synthetic INT8 matrix jobs. Memory follows the moving calendar through job a, the stationary calendar through b and the moving calendar again. Setup applies to the first job. The design set covers all 990 pairs with 19 ≤ a < b ≤ 63, starting at phase 2,017. Three distinct pauses each cost two clocks. The reference knows the future and may pause after jobs 3–63. Excess is total elapsed time minus that reference for the same batch.

The controller can pause after jobs 19–63. It starts with the [74-entry policy](LATE_FEEDBACK.md), pausing after job 20. Divide the job 33 duration and the elapsed time through job 39 by 16, rounding down. Four keys request another duration. All other keys keep their schedules. The controller receives no switch indices.

| Bins at jobs 33 and 39 | Second pause | Read job | Last pause from reported duration | If missing |
|---|---:|---:|---|---:|
| 57 and either 2196 or 2197 | 43 | 47 | 50 for 928–959, otherwise 62 | 56 |
| 57 and 2199 | 53 | 48 | 54 below 887, otherwise 59 | 54 |
| 55 and 2207 | 53 | 55 | 62 below 887, otherwise 60 | 61 |

Job 48 is deliberately **before** pause 53. Waiting until after that pause would preclude a one-job lookup before boundary 54. Observations include independent integer errors from −2 to +2 clocks. The measured duration excludes the pause. Replay uses only the already committed prefix to obtain it. No earlier action is edited.

The rules came from enumerating candidate sample jobs and compatible durations for the four keys whose original peaks exceeded 710. For job 47 a single threshold would miss the middle band. The extra cost is an optional duration read, comparison logic and storage of the pending decision. Exactly 545 design pairs can request a read for some allowed error. This is a logical cost. Clock frequency, area, power and sensor overhead have not been measured.

For a single stream, feed the same calendar rows as above to `build/late-feedback --adaptive`, followed by lines of four integers. Supply duration, elapsed time, requested job and extra duration. Use −1 for a missing reading and `0 -1` when no third reading is requested. The program checks the job and emits three pause boundaries. For example, `924 35151 47 942` gives `20 43 50`.

## Why a cleverer causal policy cannot guarantee 709

Enumerate all 14,190 triples per future and retain those within the chosen excess limit. Two futures with identical memory histories through job j must have identical pause histories through j. Even a perfect sensor cannot reveal a later switch. Project each retained triple onto the pauses through that job and intersect the sets. A zero-error run alone suffices for the lower bound.

| Futures | Last shared job | Common pause histories at 709 | At 710 |
|---|---:|---:|---:|
| A (28,38) and B (28,40) | 38 | 81 | 84 |
| C (38,41) and the joint histories of D (39,41) and E (39,45) | 38 | 30 | 32 |
| Both groups together | 28 | **0** | **4** |

First intersect D and E through job **41**, since their first switch is identical. At 710 the four surviving choices through job 28 are no pause or one pause after 19, 20 or 21. The controller above supplies the matching upper bound over all 990 pairs and all allowed errors with valid reports. An empty intersection at 709 rules out any causal policy under the stated constraints, including one that changes its decision times.

Python enumerates the five cases using forward reachable times for the reference. The page recomputes the intersections from embedded model data. The C++ sweep uses a backward reference and replays all reachable bins and extra errors. The tests also exercise dropped readings, malformed records, the comparator endpoints and complete C++ flight traces for selected witnesses.

## Freeze the policy and change the launch

Each comparison uses the worst allowed sensor errors for each batch, with reports present. Wins mean lower excess for the adaptive policy.

| Batches | Count | Wins / ties / losses | Job 39 peak | Adaptive peak |
|---|---:|---|---:|---:|
| Design set | 990 | 276 / 511 / 203 | 732 | 710 |
| Same pairs, all other phases | 2,089,890 | 19,757 / 2,050,093 / 20,040 | 1,658 | 1,658 |
| Phase 2,017 with 2 ≤ a < 19 and a < b ≤ 63 | 901 | 0 / 860 / 41 | 1,188 | 1,188 |

The phase-36 case (57,63) reaches 1,658. In 1,612,069 other-phase batches at least one possible key is absent and triggers the existing default. The early-switch sweep includes the seven previously examined examples. These results limit where the 710 guarantee applies. Losing the extra report restores the job 39 peak of 732 on the design set. Losing only the first or second original report gives 750 or 858, respectively. Losing both gives 858.

This is a synthetic scheduling result. RTL timing and physical hardware remain unverified.
