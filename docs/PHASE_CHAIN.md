# When an early lead disappears

[Explore the job sequences](../phase-chain.html) · [Experiment](../examples/phase_chain.py) · [Independent-start study](PHASE_SETUP.md)

A controller that starts work immediately after commit also determines **when** its next request will reach memory. Can an estimate based on identical, independent starts predict the winner?

In the moving-phase example starting at zero, an eight-clock setup saves 40 clocks on job one. The lead disappears on job seven. At job 64 the delayed schedule is **832 clocks behind**. Both paths eventually average 924 clocks per job. The accumulated loss at this starting phase does not imply a permanent throughput loss.

## Reproduce

From the project folder use a C++17 compiler, Make, Python 3.10+ and Node.js 18+.

```sh
make phase-chain-check
```

This builds the flight executable, unrolls selected job chains, regenerates the transition table, compares two ways of predicting long sequences and checks the offline controls. Open `phase-chain.html` locally. Choose **Early lead fades**, then move the job count from 1 to 7 and 64. For raw durations use `python3 -B examples/phase_chain.py --json flights.json` with a new filename.

For a short replay without the transition table, run this after building.

```sh
python3 -B - <<'PY'
from examples.phase_chain import flight
times = [0,0]
for job in range(1,65):
    for i in range(2):
        delay = 8 if job==1 and i else 0
        r = flight(times[i],delay,'progress',True)
        times[i] += r['transaction']['commit_cycle']+1
    if job in (1,7,16,64):
        print(job,*times,times[0]-times[1])
PY
```

## What crosses a job boundary?

The workload is a signed 3×5 by 5×4 product on a 2×2 mesh with four banks per side. Each job starts with reset, cancels two grants on the following edges and waits for stale replies before live issue. It uses same-edge evidence and an unregistered free signal. A job that commits at local clock 925 occupies **926** clocks, including clock zero. There is no idle gap or overlap between jobs.

The Python driver launches a fresh C++ process per measured transition. The learner, operands, queues and transaction state start fresh each time. Every commit must be quiet, with no retirement tail. Thresholds are assumed reusable for this unchanged layout, so only job one pays the selected setup delay. The simulator computes the plan on each invocation. The cost is a modeled charge.

The external clock continues. Read, response, write and commit READY patterns have periods 2, 22, 3 and 2. Memory service takes 24 clocks except at slow phase 59 modulo 64, where it takes 59. In the moving case a per-job trigger changes the slow phase to 60 at local edge 133. The next job restores phase 59. The underlying 64-clock counter never restarts. The fixed case has no shift during execution. Both cases use a correct initial hint.

## From clock traces to a finite graph

The least common multiple of the periods is 2,112 clocks. Commit accepts only on odd absolute clocks, so the next job always starts on an even one. This leaves 1,056 possible phases. For each phase and each motion case, the following five columns store elapsed clocks.

| Column | First launch | Later launches |
|---:|---|---|
| 0 | Wait, no setup | Wait |
| 1 | Progress, no setup | Progress |
| 2 | Wait, eight setup clocks | Wait |
| 3 | Progress, eight setup clocks | Progress |
| 4 | Progress, 27 setup clocks | Progress |

Eight clocks reproduce a timing boundary from the previous study. The 27-clock scenario charges one clock per active diagonal and three writes. The wait control uses the same idle time but never overrides a wait.

For phase p and duration D, the next phase is (p + D) mod 2,112. A state includes the column so the first delay cannot recur when a warm job revisits the initial phase. On repetition, sum the prefix, whole loops and remaining jobs. A separate calculation composes transition vectors by powers of two. The two methods agree for every start and column at 1, 2, 4, 8, 16, 64, 256 and one million jobs.

## Results

The table compares column 3 to column 1. Positive savings mean the eight-clock setup finishes earlier. All rows use the moving case.

| Start | Job 1 savings | Job 16 savings | Job 64 savings | Warm loop clocks/job | Delayed loop clocks/job |
|---:|---:|---:|---:|---:|---:|
| 0 | +40 | −346 | −832 | 924 | 924 |
| 6 | −10 | +46 | +930 | 924 | 905.14 |
| 28 | +34 | −106 | −990 | 905.14 | 924 |

At start zero, the warm schedule spends 892 clocks on job seven and the delayed schedule spends 964. A 54-clock lead becomes an 18-clock deficit. The matched eight-clock wait control also finishes 64 jobs in 59,048 clocks at this start. Warm progress takes 58,216.

An independent-start forecast repeats the original phase every time, paying setup once. For column 3 versus 1, it predicts that the first job's lead or loss persists unchanged. Strict reversals below count only opposite signs, excluding ties on either side.

| Slow phase | Faster at 64 | Tied | Slower | Strict reversals | Savings range |
|---|---:|---:|---:|---:|---:|
| Fixed | 160 | 758 | 138 | 80 | −222 to +222 |
| Moving | 243 | 642 | 171 | 199 | −1,234 to +1,254 |

With fixed latency phases, all measured paths reach a 37-job loop lasting 33,792 clocks. With a per-job shift, warm progress reaches a seven-job loop lasting 6,336 clocks from 90 starts and a 16-job loop lasting 14,784 clocks from 966 starts. Eight setup clocks switch 58 starts to the faster loop and 40 to the slower one. This makes the choice sensitive to the start phase. Keep the default unchanged.

## Checks and limits

- The simulator supplies 10,560 full flights. The Python calendar checks every clock through both interrupted generations and final publication, including rotated port patterns. A separate check uses absolute clock indices for READY, live service and acceptance, signed products and quiet boundaries. Both cancelled issues, drops and the ordered packet contents must agree across the five policies at each start.
- The tests run both schedules directly for 64 jobs at starts 0, 6 and 28. They also cover odd initial offsets, wraparound, invalid tables, repeated cold phases, missing clocks, corrupted pins and a fabricated retirement tail.
- The million-job results use deterministic projections. Only the underlying transitions and selected short chains execute in the C++ model. This fixture does not include persistent traffic from other jobs, random stalls, varying shapes or measured hardware timing. The previous reuse estimate assumed independent starts across a different workload mix. Neither result establishes a general break-even point.
