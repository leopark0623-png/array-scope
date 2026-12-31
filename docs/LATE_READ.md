# When should the controller move the final pause?

[Offline experiment](../timestamp-margin.html#readback) · [C++ controller](../examples/late_feedback.cpp) · [Python replay](../examples/late_read.py) · [Tests](../tests/test_late_read.py)

The [previous timer](TIMESTAMP_MARGIN.md) allowed the extra interval to come from two noisy timestamps. The other measurements still assumed ±2 clocks each. If every count is the difference of two reads with errors up to two clocks, each difference can be off by four. This can change which duration bin the controller sees and even which sample it requests.

The new opt-in mode keeps the first pause after job 20. At job 39 it uses the earlier interval to separate previously ambiguous bins. For 12,197 of 3,993,792 synthetic batches it also schedules a read at job 51. That read can change the final pause from 55 to 59. It improves 1,144 batch scores over retaining 55 and leaves the rest unchanged.

## Two batches with identical reports

Open the second experiment after extracting the project ZIP. Both batches start at phase 1,854. Each reports a job 33 duration of 924, elapsed time of 36,074 at job 39 and 29,568 clocks from completion 3 to completion 35. The memory calendar switches after jobs a and b. Each row shows **excess clocks** relative to the best three pauses with advance knowledge.

| a, b | Jobs 40–51 including the pause after 47 | Keep 55 | Move to 59 | Controller |
|---|---:|---:|---:|---:|
| 35, 56 | 10,832 | 906 | 718 | 718 |
| 49, 50 | 10,986 | 984 | 1,320 | 984 |

With a threshold of 10,861 the two outcomes remain distinct for every allowed error. Drop the report to retain 55 in both cases. Raise the threshold to 11,000 to see why always moving the pause costs the second batch 336 clocks.

## Reproduce

From the project root with Make, C++17, Python 3.10+ and Node.js 18+:

```sh
make build/flight build/late-feedback
python3 -B examples/late_read.py
python3 -B - <<'PY'
from examples.late_feedback import ROOT, source, stationary, table
from examples.late_read import replay
import subprocess
c = table(),stationary()
print(replay(c,[(924,36074,0,29568,51,v) for v in (-1,10832,10986)]))
subprocess.run([ROOT/'build/late-feedback','--wide-audit'],
               text=True,input=source(c),check=True)
PY
make late-feedback-check
```

The replay returns (20,47,55), (20,47,59) and (20,47,55). The six fields for `--wide` are the job 33 duration, elapsed count through 39, two raw 16-bit counter readings after jobs 3 and 35, requested sample job and its reported count. Only the difference between the two raw readings matters. Use −1 for missing data and the pair 0, −1 if no read is requested. A missing endpoint disables the interval rules. A missing requested report keeps the provisional plan. Incorrect sample tags, zero durations and out-of-range readings fail. As in the earlier replay, the caller must provide the correct job tag.

## Decision order

Keep the [guarded](FALLBACK.md) and [timestamp](TIMESTAMP_MARGIN.md) decisions, then apply the following overrides only to unseen keys with both original reports present. Each bin is the count divided by 16 and rounded down. All ranges are inclusive.

| Duration bin | Elapsed bin | Measured interval 3→35 | Last two pauses |
|---|---|---|---|
| 60 | 2249–2251 | 29,612–29,630 | 42, 46 |
| 58 | 2241–2254 | 29,576–29,644 | 43, 57 |
| 57 or 58 | 2251–2257 | 29,564–29,572 | 47, 55 with a read at 51 |

For the last row, use a **fresh interval** starting after job 39. It includes the two clocks spent pausing after job 47. Move the last pause to 59 if the report is at most 10,861. In the search over compatible batches, the first true interval where moving to 59 could hurt was 10,866. Subtract four clocks of uncertainty and exclude that lower endpoint. Original requests at 47, 48 and 55 still measure individual job durations. The original modes and table training ranges remain unchanged.

One rejected design replaced the earlier timing bit entirely. Phase 1,730 with switches 2 and 3 has a true interval of 29,608. The narrower bin-60 rule alone would have restored the default plan and increased excess from 1,106 to 1,470. Keeping the previous decision outside the overrides fixes that case.

## Full sweep

Each batch runs 64 INT8 jobs under a moving, stationary, then moving memory calendar. The same 2,112 phases and 1,891 switch pairs were used for selection and evaluation. The oracle can pause three times after distinct jobs 3–63. Each pause costs two clocks. For each controller separately, maximize excess over all independently allowed integer errors from −4 through +4, then compare the two maxima for that batch. The sweep visits every reachable pair of bins and enumerates interval and requested sample errors where relevant. It assumes all requested reports arrive, except for the explicit job 51 omission in the last comparison.

| Baseline → candidate | Improved | Worse | Peak before → after | Total clocks saved across batch maxima |
|---|---:|---:|---:|---:|
| Guard → previous timestamps | 53 | 14 | 1,714 → 1,714 | 17,168 |
| Guard → wide | 8,105 | 0 | 1,714 → 1,570 | 1,103,886 |
| Previous timestamps → wide | 8,070 | 0 | 1,714 → 1,570 | 1,086,718 |
| Wide without job 51 → wide with job 51 | 1,144 | 0 | 1,570 → 1,570 | 145,760 |

The 99th percentile remains 1,278 in every row. Most batches tie. The summary lines use the [guard audit format](FALLBACK.md). The requests line counts batches that may and must request 51, then batches where widening the error reaches an additional bin pair that asks for an original late sample (16,985). The last count includes cases that already requested a sample through another key.

### Why a better maximum can hide a loss

Hold the duration and elapsed bins fixed before maximizing the remaining errors. Compared with the guard, the previous policy loses on 14 batch/key combinations and the new policy loses on **4,914**, by up to **370 clocks**. The job 51 read itself loses on zero combinations relative to omitting that read. The last audit line reports these counts, then the largest guard penalty and its phase and switches. The controller can spend clocks on a particular reading even when the worst reading for that batch is no worse.

The Python replay independently reconstructs eleven batches with the identical true triple (924, 36,037, 29,568). A legal +4 duration error selects bin 58 instead of 57. At this key the guard uses 40 and 51. With the first pause fixed at 20, enumerate all 276 fixed continuations after jobs 40–63. The best peak on these eleven witnesses is 1,570. Only (41,48), (47,53) and (47,55) reach it, and each increases at least one witness by 370 relative to the guard. This lower bound applies to a shared fixed continuation at job 39. A later observation changes the information available.

The simulator charges no extra time for reading counters or evaluating the policy. The error model allows independent differences, including a separate start read for the job 51 interval. Reusing a noisy endpoint may correlate the errors. This is a finite synthetic comparison with no RTL timing or hardware measurements.
