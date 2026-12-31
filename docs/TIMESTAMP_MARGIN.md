# How much clock error can a pause decision tolerate?

[Offline experiment](../timestamp-margin.html) · [Controller](../examples/late_feedback.cpp) · [Independent check](../examples/timestamp_margin.py) · [Tests](../tests/test_timestamp_margin.py)

A timer read twice with up to two clocks of error per read can misstate the interval by four clocks. That breaks the [previous timing bit](WINDOW_PAIR.md). In the same synthetic sweep, moving the first read from job 6 to job 3 and changing the acceptance range removes 1,496 worst-case regressions relative to the guarded controller. The 99th percentile stays at 1,278 clocks.

## Try it

Open the experiment locally after extracting the ZIP. Leave the first batch selected. A start error of −2 and a stop error of +2 move the old interval from 26,836 to 26,840. This false hit adds **376 clocks**. The new interval moves from 29,568 to 29,572 and stays below its threshold. Toggle the initial counter value to verify that rollover leaves both decisions unchanged.

The two low-edge examples show a different failure. Select phase 2,061 with a +3 start error and −3 stop error, then phase 2,066 with the opposite errors. Both intervals read 29,574. The first batch needs the substitute plan to stay within budget. In the second it would add 280 clocks. The broader argument below tests every eligible plan and interval.

## Reproduce

Use C++17, Make, Python 3.10+ and Node.js 18+ in the project root.

```sh
make build/flight build/late-feedback
python3 -B examples/timestamp_margin.py
python3 -B - <<'PY'
import subprocess
from examples.late_feedback import ROOT, source, table, stationary
prefix = source((table(),stationary()))
for mode,rows in [
    ('--timestamps','924 35966 52700 16808 0 -1\n924 35966 -1 16808 0 -1\n'),
    ('--timestamp-audit','')]:
    subprocess.run([ROOT/'build/late-feedback',mode],text=True,input=prefix+rows,check=True)
PY
make late-feedback-check
```

The first replay wraps and yields 29,644 clocks, selecting pauses after 20, 43 and 57. The second loses the first timestamp and keeps 20, 40 and 51. Each pause costs two clocks.

Replay fields are job 33 duration, elapsed count through job 39, raw counts after jobs 3 and 35, optional sample job and its duration. Use 0 and −1 for no sample. Both raw counts accept 0 through 65,535. A missing endpoint (−1) disables the change. Invalid encodings fail. The stream assumes correctly tagged readings from one counter at the requested completions. Subtract modulo 65,536. The 32 jobs include the gap after 20, so even 32 × 975 + 2 + 6 is below a full turn. A stale yet well-formed reading cannot be diagnosed this way.

At completion 35, keep one bit for an inclusive difference of **29,575 through 29,645**. This needs a saved 16-bit start count until then. At completion 39 only the same eleven unseen bin pairs as before can use that bit. Missing data, recognized bins and optional late samples keep the [guarded behavior](FALLBACK.md).

## Matched stress test

Each of 2,112 phases runs the same 1,891 moving–stationary–moving calendars for 64 INT8 jobs. A batch score is its worst excess over the best three pauses with advance knowledge. The two original reports and requested late duration retain their independent ±2 errors. Only the additional interval changes. A ±4 difference covers all 25 combinations of independent ±2 endpoint errors. The last two rows stress the difference directly.

| Interval | Error | Better than guard | Worse | Early peak¹ | Overall peak | Worse at a fixed key² |
|---|---:|---:|---:|---:|---:|---:|
| Jobs 7–35 | ±4 | 85 | 1,496 | 1,714 | 1,714 | 1,810 |
| Jobs 4–35 | ±4 | 163 | 0 | 1,524 | 1,570 | 0 |
| Jobs 4–35 | ±5 | 163 | 0 | 1,524 | 1,570 | 0 |
| Jobs 4–35 | ±6 | 102 | 0 | 1,714 | 1,714 | 0 |

¹ Batches whose first switch follows a job numbered below 19. The guarded peak is 1,714. Scores are clocks. All other batches tie the guard in the better/worse counts.

² Counted over 50,555 eligible batch and bin combinations. Maximizing over keys first could hide a regression. Each audit summary uses the [earlier fields](FALLBACK.md). The following line gives eligible count, regressions at a fixed key and early peak. Repeated bin values are equivalent because only their quotients by 16 reach the decision.

## Why the margin stops at five

Fix the first pause after job 20, the same eleven eligible keys, one pair of completion reads among jobs 1–39 and one contiguous accepted interval of elapsed counts. Use one shared replacement with two distinct pauses after jobs 40–63. Require a peak at most 1,570 and no increased cost for any eligible batch at any legal key.

The Python check uses twelve batches. It reconstructs their completion times and tests all 276 continuations against an independent forward search for the ideal elapsed time. The regression checks that each batch can actually reach an eligible key and that its guarded plan is 20 / 40 / 51.

For a candidate timer, let L and H be the smallest and largest true intervals among batches that exceed the cap under the guard. To guarantee correction with error radius r, the accepted interval must contain [L − r, H + r]. Any batch in [L − 2r, H + 2r] can therefore trigger the change. Discard any plan that harms such a batch or misses the cap. At radius six **all 741 timer pairs fail**. At five, four pairs survive these twelve examples. Only the full sweep establishes the positive result for the chosen pair.

## A different counter can still break the bound

The five-clock margin applies only to the extra interval. At phase 2,039 with switches 18 and 20, job 33 takes 956 clocks. Reporting 958 leaves the guarded plan in place. Reporting 960 crosses into bin 60 and increases excess from 1,236 to 1,350, even with the exact interval. At phase 1,868 with switches 6 and 7, reporting 928 instead of 926 suppresses the change and restores 1,714. Both +4 duration errors are outside the original ±2 contract and have regression tests.

This is a finite design bound. Different keys, multiple windows, additional plans or a different first pause are outside the proof. Selection and evaluation use the same calendars. The simulation assigns no extra latency to timer access and supplies no RTL or physical measurements.
