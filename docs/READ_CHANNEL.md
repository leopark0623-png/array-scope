# When does a timer read slow down a matrix batch?

[Open the offline experiment](../read-channel.html) · [C++ model](../examples/late_feedback.cpp) · [Independent reconstruction](../examples/read_cost.py) · [Tests](../tests/test_read_cost.py)

The [late read policy](LATE_READ.md) samples time after job 51 to place a two-clock pause after job 55 or 59. The sample was previously available immediately. How long can a controller wait for it, and what happens if waiting also stops job launches?

## Reproduce the reversal

Extract the ZIP and open the experiment locally. Select **One-clock stall**. Both controllers receive the same sample after one clock. Both keep the pause after job 55. Only one controller stops the next launch.

| Phase 36, switches after 52 and 61 | Keep computing | Wait one clock |
|---|---:|---:|
| Job 52 start, absolute clock | 47,044 | 47,045 |
| Job 52 duration | 892 | 881 |
| Job 52 completion relative to launch of job 1 | 47,900 | 47,890 |
| End of job 64 relative to launch of job 1 | 58,624 | 58,912 |

The shift changes when the sample read occurs. In the flight traces for job 52, local cycle 0 agrees. At cycle 1 the sample read changes from false to true. Job 52 finishes ten clocks earlier, job 53 finishes thirty clocks later, and the batch loses 288 clocks. Replaying both paths through the flight simulator checks every job duration and signed matrix result. The best three pauses with advance knowledge take 57,560 clocks for this case.

Run from the project directory with Make, C++17, Python 3.10+ and Node.js 18+.

```sh
make build/flight build/late-feedback
python3 -B - <<'PY'
from examples.read_cost import table, stationary, traces
c = table(), stationary()
records = [(36,52,61,block,0,1,0,0,0,0,0,0) for block in (0,1)]
for state, jobs in traces(c,records):
    print(state)
    for j in (52,53,64):
        start, duration, gap, stall = jobs[j-1]
        print(j, start, duration, start + duration - jobs[0][0])
PY
python3 -B examples/read_cost.py
python3 -B examples/read_cost.py --json
make read-channel-check
```

The first data command reconstructs the sweep in Python. The second generates the C++ data embedded in the page. The test target compares both and checks the interactive script with a minimal DOM. Run `make late-feedback-check` to include the earlier policy regressions.

## Channel contract

* A 16-bit free-running counter sampled at completions 39 and 51 gives the difference for jobs 40–51, including the two clocks after job 47. Subtract modulo 65,536. The launch and both completion timestamps each have an offset in −2…2. A positive offset at 39 increases the first elapsed report and decreases the second. The job 33 duration and the 3→35 interval have separate difference errors in −4…4.
* Age zero is completion 51. The producer presents the captured value after the selected latency. The receiver then keeps ready low for a specified number of clocks. The payload stays fixed. A transfer at or before completion 55 counts, including the decision edge itself. A value ≤ 10,861 moves the final pause to 59. Otherwise the controller retains 55. An expired request cannot change a later decision.
* In overlap mode jobs 52–55 proceed normally. In blocking mode job 52 waits for latency plus backpressure. This shifts every subsequent lookup into the periodic memory calendar. The two earlier programmed pauses after 20 and 47 are unchanged. A timing stall adds to the pause budget.
* The C++ model skips clocks between decision events. The Python trace test steps valid and ready separately. There is one outstanding read with a contiguous wait and no contention with the data port. Arbitration, queueing across batches, reset during a transfer and clock-domain crossings are outside this model.

The Python wrapper supplies the existing flight tables to `--read-trace`. Each following input record contains twelve integers, in order.

| Fields | Range or meaning |
|---|---|
| phase, a, b | 0…2111 and 2 ≤ a < b ≤ 63. The stationary calendar applies to jobs a+1 through b. |
| block, latency, busy, origin | 0 for overlap or 1 for blocking, followed by three unsigned 16-bit values |
| duration error, span error | Each −4…4 |
| launch, job 39 and job 51 timestamp offsets | Each −2…2 |

Only batches requesting job 51 are valid here. The summary gives the sample, first valid age, proposed transfer age, deadline age, acceptance flag, last pause position and total clocks. Each job row gives its index, absolute start, duration, programmed gap and extra stall before the next job. Invalid records exit with status 2.

## How much slack matters?

The scan covers 2,112 launch phases and 1,891 switch pairs. Of 3,993,792 synthetic batches, 12,197 request job 51. The C++ scan checks that membership is invariant over all allowed early report bins and span errors. This leaves the same two early pauses and provisional final pause. All nine possible late difference errors are reachable with a shared middle timestamp. The scan takes the worst elapsed time for each batch and compares it with omitting the read while keeping 55. The Python reconstruction shares the flight duration tables but independently selects batches and computes both endings.

Every response is on time through age **3,548**. The latest deadline is 3,772. Only five deadline groups change the worst-case savings. Try **Full savings** and **One clock late** to see why the first useful cutoff differs from the earliest deadline.

| Last accepted age | Batches losing a benefit one clock later | Clocks lost across that group |
|---:|---:|---:|
| 3,556 | 418 | 38,456 |
| 3,604 | 86 | 10,664 |
| 3,656 | 64 | 3,840 |
| 3,670 | 64 | 4,224 |
| 3,702 | 512 | 88,576 |

At age 3,556 the read still saves 145,760 clocks across 1,144 batches. At 3,557 it saves 107,304 across 726. At 3,703 the benefit is gone. These results assume overlap.

| Blocking clocks | Faster | Equal | Slower | Largest increase | Sum of changes |
|---:|---:|---:|---:|---:|---:|
| 0 | 1,144 | 11,053 | 0 | 0 | −145,760 |
| 1 | 5,029 | 5,630 | 1,538 | 288 | −416,678 |
| 2 | 3,762 | 4,313 | 4,122 | 288 | −94,144 |
| 4 | 4,451 | 2,072 | 5,674 | 306 | +52,626 |

A one-clock stall lowers the sum while increasing latency for 1,538 individual batches. The aggregate weights every synthetic case equally. It cannot predict average hardware speed. The `stalls` rows in the JSON also include the peak excess over the advance-knowledge reference before the signed sum, and a phase and switch pair witnessing the largest increase at the end. The reference and the no-read comparison answer different questions. All timings are model clocks. No RTL simulation, resource estimate or physical measurement is implied.
