# Choosing three pauses before launch

[Open the planner](../phase-gaps.html#finite) · [Input trace](../examples/split-pauses.json) · [Periodic experiment](PHASE_GAPS.md)

A controller must pause for two clocks after three distinct jobs in a sequence of 64 matrix products. It has to choose the positions before it knows the launch phase or whether setup is needed. How far can a single schedule fall behind a scheduler that knows both?

**Pause after jobs 17, 32 and 51.** Across 4,224 modeled scenarios this reduces the worst excess over the scenario-specific minimum from 1,854 to 1,248 clocks, a 32.7% reduction in worst-case regret. The objective measures the price of missing information. A smaller regret does not guarantee a faster individual run.

## Try it

From the project folder with Make, C++17, Python 3.10+ and Node.js 18+ run

```sh
make finite-check
python3 -B examples/shared_schedule.py
python3 -B examples/finite_schedule.py examples/split-pauses.json --direct
```

Use `make phase-gaps-check` to regenerate and audit the underlying 10,560 flight measurements against the embedded table. Open `phase-gaps.html` locally and follow **Plan three pauses**. Select **Even spacing’s worst case**, then **Minimax**. For a counterexample, return the planner phase to zero. Moving a slider changes one boundary while keeping three pauses in order. The two optimum buttons apply the chosen policy’s earliest optimal placement to *both* policies. Copy the JSON from the panel into a file to replay a selection with the last command.

### Phase zero, elapsed clocks

| Pause after jobs | Warm | Delayed |
|---|---:|---:|
| 16, 32, 48 (uniform) | 58,496 | 58,156 |
| 17, 32, 51 (minimax) | 58,156 | 58,520 |
| 14, 24, 61 (warm optimum) | 57,358 | 58,832 |
| 10, 28, 38 (delayed optimum) | 58,684 | 57,448 |

The common schedule saves 340 clocks for warm and costs 364 for delayed relative to even spacing. Each policy has two optimal placements here. Comparing the two minima as if they used the same schedule would give a misleading policy comparison.

## Finite input contract

The [replay tool](../examples/finite_schedule.py) takes a JSON object with exactly three fields. All values must be integers, including each list element. Duplicate keys, booleans and fractional values are rejected.

- `start` is the first phase from 0 through 2,111.
- `jobs` is a count from 1 through 64.
- `gaps` contains exactly `jobs - 1` idle counts from 0 through 65,535. Entry zero follows job one. There is no leading or trailing idle time.

For example, `{"start":2111,"jobs":4,"gaps":[1,0,3]}` crosses a period boundary. The program prints one JSON record per policy. Commit clocks are absolute and inclusive. Total time is last commit plus one minus start. With `--direct` each job also runs the C++ simulator and its independent Python clock checks. The tool optimizes placement only when all nonzero pauses have the same width. Mixed widths and empty budgets replay as supplied. Missing entries never repeat implicitly.

## How the two searches differ

**Known scenario.** After each job the forward dynamic program keeps the least elapsed time per pair of first free phase and number of pauses spent. Any later arrival at the same state has identical options and future costs. Tied paths contribute to the optimal count. The earliest tuple of job numbers represents them. With K pauses, each layer has at most 1,056 × (K + 1) states because commit accepts on odd clocks. For the uniform input at phase zero, the warm and delayed searches peak at 210 and 200 states respectively. Each record also carries a tuple of up to K positions.

**Unknown scenario.** For each schedule S and scenario x, subtract the fastest legal time for x from the time of S at x. Minimize the largest difference over all scenarios. The [shared search](../examples/shared_schedule.py) enumerates all 39,711 triplets twice, once for the minima and once for the worst differences. Job one is independent of the pauses. Its cost cancels within each scenario. The 2,112 starts and two setup policies leave 368 distinct first free phases. Precomputed gapless runs connect the four segments without storing a full schedule-by-scenario matrix. The runner-up, jobs 19, 34 and 53, has a worst excess of 1,254 clocks.

### Independent checks

- The [C++ oracle](../tests/finite_oracle.cpp) works backward from the last job. It compares cost, number of solutions and first witness against forward Python at all 4,224 scenarios. For the shared search it steps individual jobs across original scenarios and stops a candidate only if it already loses to the current runner-up.
- [Tests](../tests/test_finite_schedule.py) enumerate all subsets for 1,320 small cases and both phase-zero policies at full size. A constant-duration fixture checks the exact count of 31-pause placements in 63 slots. Direct flights reproduce the uniform worst excess at warm phase 872 and delayed phase 868, and the minimax worst excess at warm phase 1,192 and delayed phase 1,190.
- The offline panel enumerates the triplets for the displayed phase. [Node checks](../tests/finite_schedule.cjs) replay exported traces and compare the displayed totals to Python.

## Limits

This is an offline bound for the [moving service model](PHASE_CHAIN.md). Each job starts fresh after a quiet commit. Both policies use progress-based retries. Only delayed pays eight setup clocks on the first job. The fixed pause count, width, signed workload and deterministic memory calendar define the search space. Both solvers share the same measured duration table. No hardware timing, RTL equivalence, overlap or online scheduling speedup is claimed.
