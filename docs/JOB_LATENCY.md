# Did an extra write cost 63 clocks?

[ArrayScope](../README.md) · [Interactive controls](../duplex.html#latency) · [Original bank comparison](SPILL_BANKS.md) · [Experiment](../examples/job_latency.py) · [CSV](../examples/job-latency.csv)

The original experiment assigned delays by request number. An extra write changed which request received a long delay. Replaying the baseline delay for each job and operation removes the entire 63-clock difference in this example. Making the extra write itself slow adds one clock back.

![One bank publishes at 80 in each replay. Two banks publish at 143 with issue order, 80 with baseline service and 81 with a slow middle write.](../examples/latency.svg)

## Reproduce

From the project directory with a C++17 compiler, Make, Python 3 and Node.js, run

~~~sh
make latency-check
python3 -B examples/job_latency.py --delay 64 --second 17 --mask 1
python3 -B examples/job_latency.py --delay 12 --second 21 --mask 1
make latency-sweep
~~~

The first target checks the model, test cases, snapshot and offline traces. The last target runs 8,192 comparisons and checks the CSV. Extract the project ZIP and open [duplex.html](../duplex.html#latency) locally. Move the delay slider and change response availability. The panel fixes the resets at 8 and 17. Each read shows the request clock followed by its response clock. The chart reports two banks minus one. The CSV uses clocks **saved**, with the opposite sign.

## Follow the final load

The [two-pass dot product](SPILL_BANKS.md) spills its first product. At clock 8, job 0 still owns an outstanding store to bank 0. Job 1 can write to bank 1 at 16 only in the two-bank run. Reset at 17 cancels job 1. Job 2 reuses bank 0, waits for the old store, then issues a read for −16,256 at clock 76 in both runs. The final sum is −127.

| Delay assignment, D = 64 | One bank publishes | Two banks publish | Explanation |
| --- | ---: | ---: | --- |
| Issue order | 80 | 143 | The repeating sequence D, 1, 1 makes the third request fast and the fourth slow. The extra store moves the final read from third to fourth. |
| Baseline replay | 80 | 80 | Match each common request's assigned delay to the one-bank run. The extra write has delay one. Both final reads return at 77. |
| Slow job 0 write | 80 | 80 | Give only the initial write delay D. All other delays are one. |
| Slow jobs 0 and 1 writes | 80 | 81 | The middle write completes at 80. The consumer must wait until 81 even though the final read still returns at 77. |

The last two rows isolate the middle write's **assigned delay**. It still occupies the response lane and a queue slot until retirement. On a lane enabled only at clocks 3, 7, 11 and so on, its response moves to 83 and publication moves from 82 to 84.

The two middle rows can differ. With D = 12 and the second reset at 21, the one-bank baseline issues four requests. Its fourth request is the final read. Matching that slow read gives publication at 48 for both policies. Giving only job 0 a slow write yields 37 for both. Matching delays preserves the baseline's timing while changing which logical request is slow in the competing design.

## Model interface

The [C++ posted port](../src/posted.hpp) accepts a comma-separated request sequence as before. A `jobs:` prefix switches to write/read pairs indexed by reset generation. Each scheduled reset needs a row in addition to the initial row, even if publication could precede the reset. The parser accepts up to 16 rows of 1–64 clocks each. Repeated requests of the same direction within one generation share a delay. Each request retains its original due clock through later resets. Service masks, arbitration and dependencies can add waiting beyond that delay.

For example, run the fourth row directly after building the model.

~~~sh
echo '1 2 1 1 18 1 1 1 8,17 1 2 3 5 7 1 2 1 1 11 2 7 9 1 2 1 1 -128 127 127 127' | build/split-k --posted alternate 2 jobs:64,1,64,1,1,1 1 --reshape overlap 1 --descriptor
~~~

Expect `commit` equal to `[2,81]` and `c` equal to `[-127]`. Python callers can use `JobDelays(((64,1),(64,1),(1,1)))` in the delay field of the posted configuration.

## Controlled comparison

For each response mask, sweep D from 1 to 64 and the second reset from 9 to 24 inclusive. Each row covers 1,024 paired runs. All accept both resets. The output consumer is always ready. Both designs use two request slots, 18 bytes of tile scratch and a single response lane. The alternating design reserves one additional KiB of external storage.

| Mask | Assignment | Two banks faster | Equal | Slower | Cases with more requests on two banks |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Issue order | 16 | 588 | 420 | 436 |
| 1 | Baseline replay | 0 | 1,024 | 0 | 436 |
| 1 | Slow job 0 write | 0 | 1,024 | 0 | 436 |
| 1 | Slow jobs 0 and 1 writes | 16 | 644 | 364 | 420 |
| 0001 | Issue order | 1 | 591 | 432 | 440 |
| 0001 | Baseline replay | 0 | 1,024 | 0 | 440 |
| 0001 | Slow job 0 write | 0 | 1,024 | 0 | 440 |
| 0001 | Slow jobs 0 and 1 writes | 10 | 594 | 420 | 432 |

In baseline replay the two designs tie in all 2,048 cases, including 876 with extra requests. **Unmatched requests receive one clock by design.** The slow middle write experiment shows why this assumption matters. It gives a worst slowdown of one clock with full service and four clocks with intermittent service. Two banks can also finish up to seven clocks earlier in that experiment.

The [Python reference](../verify/posted.py) counts resets before issue and schedules responses with a priority queue. An additional monitor reconstructs service clock by clock from accepted requests, the reset schedule and the mask. It checks the earliest eligible response with request order breaking ties. The baseline replay must reproduce all one-bank spill request and response clocks and the publication clock. The [tests](../tests/test_job_latency.py) also reject a trace with the correct sum but the wrong response time.

These are synthetic cycle counts. The baseline mapping is an offline control. It uses the one-bank trace and assumes at most one write and one read per job in this workload. It does not predict a real memory system or distinguish multiple addresses within one job. Rebuild reviewed fixtures with `python3 -B examples/job_latency.py --write`, `python3 -B examples/job_latency.py --demo --write` and `node tests/job_latency.cjs --write`.
