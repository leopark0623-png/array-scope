# Six clocks, two schedules

[Open the offline explorer](../phase-gaps.html) · [Experiment](../examples/phase_gaps.py) · [Job contract](PHASE_CHAIN.md)

A scheduler has six idle clocks to distribute between 64 matrix products. Does their placement matter if both policies pay exactly the same idle time? In this synthetic example, **277 of 2,112 initial phases switch winners** between spreading the gaps and batching them. Ties on either side count as zero switches.

## Reproduce

Use Make, C++17, Python 3.10+ and Node.js 18+ in the project folder.

```sh
make phase-gaps-check
```

Open `phase-gaps.html` locally. Select **Split 2 + 2 + 2**, then **All 6 at midpoint**. Use the job slider to stop on either side of a gap. Select **Replay a false winner** for a case where a shortcut picks the slower policy. For a fresh raw table use `python3 -B examples/phase_gaps.py --json durations.json` with a new output name.

## What the clocks mean

Both policies use progress-based retries. The delayed one pays eight setup clocks on job one only. Each job multiplies the same signed 3×5 and 5×4 matrices on a 2×2 mesh, cancels twice and ends at a quiet commit. The service counter runs continuously modulo 64. The slow phase moves from 59 to 60 at local edge 133 of each job. The shift trigger resets on the next job. The port and service periods combine to 2,112 clocks. See the [five timing columns](PHASE_CHAIN.md) for the wait controls and the longer setup case.

| Idle clocks after completed jobs | Warm total at phase 0 | Delayed total at phase 0 | Warm minus delayed | Delayed wins / ties / losses across starts |
|---|---:|---:|---:|---:|
| 2 after 16, 32 and 48 | 58,496 | 58,156 | +340 | 399 / 1,355 / 358 |
| 6 after 32 | 57,622 | 58,496 | −874 | 433 / 1,248 / 431 |
| 1 after 16, 32 and 48 | 58,520 | 59,048 | −528 | 437 / 1,317 / 358 |
| None | 58,216 | 59,048 | −832 | 499 / 1,224 / 389 |

All rows cover 64 jobs. Only the first two have the same six-clock budget. Both include idle time and end immediately after the last commit. At phase zero, batching improves the warm total by 874 clocks and worsens the delayed total by 340. Moving a gap changes which requests hit the slow bank and which responses see backpressure. A positive margin says which policy finished first for that schedule. It does not rank schedules by absolute runtime.

## A false repeat

Commit accepts on odd edges. The first free edge is even, but one idle clock moves the launch to an odd edge. The driver therefore measures every phase. It checks the previous even-phase table byte values and keeps the cold launch outside the warm loop.

After each commit, store the first free phase and the index of the next gap. Add that gap before indexing the flight table, advance by the measured duration, then advance the index modulo the pattern length. A repeated pair permits skipping whole loops. A pattern of length L gives at most 1,056 × L warm boundary states. A longer pattern costs more memory.

With split gaps and initial phase zero, the delayed path reaches phase 512 after jobs 12 and 26. The next four steps match. The fifth costs 938 clocks with the gap after job 16 and 956 without a gap after job 30. Assuming a 14-job loop gives 58,172 clocks at job 64. The true loop runs from boundary 61 to 77 and the correct total at job 64 is 58,156.

At initial phase 10 the same shortcut even reverses the decision.

| Split gaps at phase 10 | Warm | Delayed | Margin |
|---|---:|---:|---:|
| First repeated phase alone, deliberately faulty | 57,916 | 57,900 | +16 |
| Direct C++ replay and full state | 58,146 | 58,674 | −528 |

For split gaps the shortcut gives 756 incorrect margins including 134 strictly opposite winners. The no-gap control has zero incorrect margins. Run the counterexample without using the timing table.

```sh
python3 -B - <<'PY'
from examples.phase_chain import flight
for setup in (0, 8):
    now = 10
    for job in range(1, 65):
        if job in (17, 33, 49):
            now += 2
        now += len(flight(now, setup if job == 1 else 0, 'progress', True)['trace'])
    print(now - 10)
PY
```

## Checks and limits

- A Python calendar checks the C++ flights, including absolute port timing, response acceptance, signed products and stale traffic. Five columns at every phase give 10,560 flights. Selected direct sequences check 597 job boundaries against fresh executions.
- A second algorithm composes full pattern transitions by repeated squaring and adds a partial pattern. It shares the measured table and checks the recurrence at the pattern boundary, 64 jobs and one million jobs. Long runs are projections.
- The page unrolls 64 jobs. Node checks both lines against Python at every start and exercises the controls. The orange line is a negative control.
- The only cross-job state here is clock phase, schedule position and setup reuse. No overlapping jobs, persistent queues, random arbitration, physical timing or RTL equivalence are assumed. Phase counts describe a deterministic sweep, not a measured workload distribution.
