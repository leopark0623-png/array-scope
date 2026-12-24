# What if the return grant never comes on clock 15?

[ArrayScope](../README.md) · [Offline experiment](../forecast.html) · [Original deferred controller](DEFER.md)

A return port that opens every eight clocks seems predictable. But a promise about the **maximum gap** leaves the phase unspecified. In this example the expected recovery is 28 clocks, the tight worst case at gap eight is 32, and losing the grant at 15 pushes recovery to 36 by breaking the gap guarantee.

![Absolute return clocks and publication for nominal, shifted and interrupted service](../examples/forecast.svg)

## Try it

Open `forecast.html` locally. Select **As predicted**, **Shift phase**, then **Lose grant 15**. Toggle any of the eight slots or change the reset clock. The page replays C++ traces checked against Python. It includes all 255 nonempty eight-bit calendars and a 32-clock loss pattern for each reset. Run from the project root with Make, C++17, Python 3 and Node.js 18 or newer.

```sh
make forecast-check
python3 -B examples/forecast.py --sweep
echo '1 2 2 1 20 1 1 1 2 1 2 3 5 6 7 8 1 1 1 1 -128 127' | build/split-k --posted address 2 6,1 00010000 --reshape overlap 1 --descriptor --tags 2 4 4 --forecast 00000001
```

The command replays the shifted row. The posted mask is the **actual** service trace, repeated from absolute clock 0. Replace it with `00000001` for nominal timing or `00000001000000000000000100000001` for the lost grant. Keep the forecast unchanged. Replace the last option and its value with `--feedback 3` to run the handshake controller. Omit both for eager issue.

## Three ways to issue the second read

Each job needs two eight-byte descriptor words. Two physical slots reserve 16 payload bytes in every comparison. Reset cancels the job but leaves accepted requests in flight. A returned tag becomes reusable on the next edge. Activation waits until every response has retired.

* **Eager** offers as soon as a tag is free. It remains the default.
* **Forecast** computes the latest second read preserving two nominal response dates. It uses the programmed read calendar and a separate forecast of 1–32 bits with at least one grant. The old `--defer` option assumes exact knowledge of the return mask.
* **Feedback** starts a timeout H of 1–32 clocks when A issues at t. Offer B at the first free slot from t + H, or one clock after the first descriptor transfer at or after t, whichever permits earlier issue. Even a stale reply can free the slot. The decision uses observed transfers and elapsed time. A stalled offer stays pinned. A countdown for H = 3 needs two bits in principle. The simulator stores a release clock, and no area estimate is claimed.

## First divergence

The old job starts at 0. Reset at 2 replaces it with −128 × 127. All interfaces except the return port are ready. Both reads have four clocks of latency. Recovery counts clocks after reset through publication. All paths return −16,256.

| Actual grants | Discard | Useful replies | Publish | Recovery |
|---|---:|---|---:|---:|
| 7, 15, 23, 31 | 7 | 15, 23 | 30 | 28 |
| 3, 11, 19, 27 | 11 | 19, 27 | 34 | 32 |
| 7, 23, 31 | 7 | 23, 31 | 38 | 36 |

In the shifted case the grant at 3 is too early for the old reply due at 4. With a lost grant the nominal and interrupted traces agree through 14. At 15 the same reply is valid on both paths, but only the nominal path accepts it. At the absolute deadline of 30, only the nominal path has published. The [regression](../tests/test_forecast.py) checks the common prefix, the first divergent handshake and the final values.

## Exact bound for this reset

Assume at least one enabled response edge in every G consecutive clocks. This derivation applies only to reset at 2, the two four-clock reads, direct operands, no spills, forecast `00000001` or feedback H = 3 and the scalar replacement above. It requires no repeating service pattern.

Both policies leave one cancelled request due at 4. Replacement A issues at 3 and becomes eligible at 7. Let s be the stale receipt, b the B issue, and u and v the useful receipts. The following equations give the latest possible clocks.

```text
s = 4 + G − 1
b = s + 1             (feedback, the stale transfer frees a tag)
b = max(11, s + 1)    (forecast, B is held until at least 11)
u = max(7, s + 1) + G − 1
v = max(b + 4, u + 1) + G − 1
recovery = v + 7 − 2
```

Each receipt must wait for eligibility and the previous receipt to clear. Every right-hand side is nondecreasing in prior dates. The last seven clocks cover activation, two operand reads, array advance, merge, staging and publication. To attain the bound, disable exactly G − 1 edges starting when each receipt becomes eligible and grant on the next edge. Fill all other slots with grants. These disjoint waits respect the gap at every boundary.

| G | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Forecast worst | 20 | 21 | 22 | 23 | 24 | 26 | 29 | 32 |
| Feedback worst | 14 | 16 | 18 | 20 | 23 | 26 | 29 | 32 |

The [construction](../examples/forecast.py) enumerates all 8³ wait triples per policy for G up to eight. All 1,024 predicted issue and return sequences matched the C++ model. For this fixture, G = 6 is the largest integer gap that guarantees the 28-clock target for both policies. For G = 7 an admissible sequence takes 29 clocks.

## How much does feedback help?

All eight-bit masks have equal weight in this sweep. Each row compares feedback H = 3 to the same fixed forecast across 255 masks. Negative differences save clocks. The uninterrupted row counts the full original job.

| Reset | Faster | Equal | Slower | Feedback minus forecast |
|---|---:|---:|---:|---:|
| None | 250 | 5 | 0 | −8 to 0 |
| 2 | 221 | 34 | 0 | −7 to 0 |
| 4 | 247 | 2 | 6 | −11 to +8 |

At reset 4 with nominal service, feedback already sent B at 3. It takes 34 clocks to recover versus 26 for forecast. The timeout trades early issue against cancellation cost. These counts are specific to the selected workload and forecast. The mask grid gives dense service much more weight than a single-grant calendar.

## Broader regression and limits

For general jobs the [budget checker](../verify/restart_bound.py) allows H − 1 extra clocks for feedback. For forecast it adds R + 2F − 2, where R is the maximum read gap and F the forecast gap. The first possible B read can take R clocks, grant rounding adds at most F − 1 and a collision adds at most F. Subtract the ordinary first offer clock. Actual service and spill costs are accounted separately. The phase-aware audit uses the actual replay calendar offline. It is unavailable to the feedback controller.

```sh
python3 -B examples/deadline.py --sweep --descriptor --tags 2 4 1 --feedback 5
python3 -B examples/reshape_stress.py --seed 123 --descriptor --tags 2 4 4 --forecast 00000001
python3 -B examples/reshape_stress.py --seed 124 --descriptor --tags 2 9 1 --feedback 8
python3 -B examples/reshape_stress.py --seed 125 --descriptor --tags 2 64 1 --forecast 00000000000000000000000000000001
python3 -B examples/reshape_stress.py --seed 126 --descriptor --tags 2 1 64 --feedback 32
```

The deadline sweep covered 7,776 runs. The stress runs covered 8,192 schedules and 6,009,591 clocks with no observed budget underestimate. Use `python3 -B examples/forecast.py --refresh` to regenerate the figure and page data after reviewing changes. The examples use synthetic masks up to 32 clocks. They do not measure physical memory, validate RTL or guarantee a deadline for arbitrary traffic.
