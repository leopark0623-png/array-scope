# A faster sample can make a slower job

[Open the budget explorer](../refresh.html) · [Workloads](../examples/refresh.csv) · [Individual waits](../examples/interventions.csv) · [ArrayScope](../README.md)

A stream of reads issued only on even clocks has a blind spot. If odd launches become faster, the controller may never see the change. The [age experiment](REGRET.md) showed that forgetting an old estimate can leave the same stream intact. What happens if the controller occasionally waits to sample the opposite phase?

## Try two opposite outcomes

Extract the ZIP and open `refresh.html` locally. Slide the budget from zero to the last bar. Each bar is a separate C++ run. All times are simulated clocks for synthetic signed dot products.

* **445** starts with a one-clock even read. A later even read launched at 24 returns at 28 with a four-clock flight. The next decision is at 30. Both phases now look slow, so Range would issue again. Refresh waits, issues at 31 and accepts a one-clock reply at 32. Range never samples a newly launched odd read after that decision. One extra wait reduces completion from 109 to 97 clocks. A second at 90 takes it to 95. The [offline minimum](REGRET.md) is 85.
* **988** changes phase at 22, 37 and 54 in each 64-clock period. Waiting at 30 produces an opposite-phase observation three clocks later. Completion goes from 103 to 110. Raising the budget one step at a time gives 109, 112, 112, 118 and 118. The first observation arrives sooner, but the resulting decisions are costly as the pattern changes again.

## What the controller can see

The [implementation](../src/stream.hpp) tracks the latest accepted interval per launch parity using the [same receiver](RANGE.md) as Range. It clips each endpoint at seven. A newly accepted read can arm a refresh when both histories exist, its launch is newer than both stored launches and its lower bound exceeds the previous upper bound for that parity by at least two clocks.

The request survives further same-parity replies. An opposite-parity reply cancels it. The next eligible decision consumes it. An outstanding forced grant takes priority, then the original Range wait rule. Only if Range would issue, the decision parity matches the armed parity and budget remains does Refresh spend one unit and wait. Either wait forces the next eligible grant. Reset clears the request, estimates and grant obligation and restores the budget.

The policy does not consult the delay table. Relative to a Range implementation already storing the two age timestamps, a possible encoding adds two bits for the three request states and ten bits for a counter spanning 0 through 512. A hardwired single wait needs one counter bit. These are logical state estimates excluding configuration, comparisons and routing. They do not predict synthesized area or clock frequency.

## Reproduce the comparison

Run from the project root with C++17, Python 3 and Node.js.

```sh
make build/arrayscope
python3 -B examples/refresh_study.py --capture 988 > case988.json
python3 -B examples/refresh_study.py --check
PYTHONPATH=.:tests python3 -B -m unittest test_refresh
node tests/refresh.cjs
```

The capture includes the metrics, the traces for budgets zero through the last effective intervention, and the trace for the ceiling of 512. Zero means omitting the flag. See the [CLI contract](MODEL.md). The largest number of extra waits observed was six.

The [study](../examples/refresh_study.py) compares each budget k to k−1. The two executions have the same prior wire history and the smaller budget issues at the selected clock. After this point both use Range once their budgets are exhausted, including any forced grant. Each difference includes downstream changes to timing and observations. The signed differences sum to the change in final completion time. This measures a policy change. The earlier [prefix search](REGRET.md) instead optimizes the remaining schedule with future information.

| Workload IDs | Range | One wait | Ceiling | Faster / equal / slower at ceiling vs Range | Worst slowdown |
|---|---:|---:|---:|---:|---:|
| 0–983 | 44,606 | 44,364 | 44,143 | 76 / 886 / 22 | 4 |
| 984–1175 | 30,754 | 30,788 | 30,834 | 22 / 126 / 44 | 15 |
| 1176–1295 | 15,330 | 15,252 | 15,256 | 30 / 74 / 16 | 9 |

Times are summed within each set. The first 984 jobs reuse the prior study. The [phase sweep](../examples/refresh_cases.py) fixes 192 cases with stable or changing service, both slot policies and six ready masks including a single acceptance every 16 clocks. After seeing the sweep, a separate 120 cases were fixed to test the one-wait budget with different flight times, ready masks, guard and sequence width. On that set one wait improves 26 jobs, ties 80 and slows 14. Neither new set triggers extra waits on its stable pairs (88 jobs combined).

Of 469 incremental waits, 188 reduce completion, 144 leave it unchanged and 137 increase it. All next grants land on the intended parity in this sample. The new 192-case sweep exposes the tradeoff. On 66 jobs where both policies get a fresh opposite-phase reply after the first intervention, aggregate delay to that reply falls from 862 to 418 clocks. On 18 more, only Refresh obtains one. Across all 192 jobs, total runtime **increases by 80 clocks**. Keep the policy optional.

## Evidence and scope

The [Python checker](../verify/prediction.py) rebuilds intervals from wire observations and examines the final group of same-parity replies between decisions. The study checks signed outputs, observed intervals against true flights, manual replay without prediction for the ceiling, and all effective budget prefixes. [Tests](../tests/test_refresh.py) include a reset between a wait and grant, illegal flag combinations, future changes and a mislabeled budget that preserves arithmetic.

In the summary CSV, `first` is the first extra wait. Both delay fields count from that decision to acceptance of a read launched later on the other parity. A value of −1 means the event was absent. `missed_phase` counts forced grants after extra waits that retained the old parity. `once` and `refresh` give completion at budgets one and 512. The detail CSV reports after minus before for each budget step. These tests cover a bounded two-credit workload family. They establish neither a general speedup nor hardware behavior.
