# How long must a sink capture run?

A correct matrix can outlive the trace used to check its delivery. With a response opportunity every eight clocks, 339 of 2,111 activated offset faults produced their first incorrect byte **after the matrix was published**. Stopping on matrix completion hides those errors. The watchdog keeps an interrupted word pending until it sees a retry offer or exhausts a service budget.

![Fraction of activated faults still hidden as the capture grows](../examples/visibility.svg)

Open the [capture duration panel](../reset-origin.html#visibility) locally after extracting the ZIP. Drag the cutoff from +16 to +46. Select a response interval to replay the longest delay, then switch to the directed three-reset cases. The curve uses the first interrupted transfer as its origin. Each step counts alarms visible through that clock, inclusive.

## Reproduce one late alarm

Run from the project directory with Python 3.10 or later. The [saved capture](../examples/late_sink.csv) needs no compiler.

```sh
head -n 93 examples/late_sink.csv | python3 -B examples/visibility.py --audit 8
python3 -B examples/visibility.py --audit 8 < examples/late_sink.csv
```

The header plus clocks 0 through 91 yields `pending`. Reset 75 interrupted a partial word and set deadline 113. Reset 88 moved that deadline to 153. The 119-clock recording yields `protocol` at clock 105. The model offered byte 1 with data 0x00 when the independent predictor expected byte 0 with data 0x63. The receiver was stalled. Waiting for acceptance would miss the first evidence.

To rebuild the example and the sweep, add Make, a C++17 compiler and Node.js 18 or later.

```sh
make visibility-check
python3 -B examples/visibility.py --case 8 75 88
python3 -B examples/visibility.py --case 8 75 88 --csv > replay.csv
cmp replay.csv examples/late_sink.csv
```

## What the monitor can infer

[Watch](../verify/visibility.py) reads contiguous clocks from power-on. The CSV columns are `edge,reset,index,data,last,fire`. Idle uses index -1 and three zeros. Each word has four little-endian bytes. An offer must have the expected index, matching last flag and acceptance consistent with the configured ready mask. A stalled offer stays stable until acceptance or reset. Reset suppresses output and discards the partial word, so a retry must offer index zero even when stalled.

The checker remembers counters, a held offer and one outstanding obligation. Its storage is independent of capture duration. The CSV reader accepts up to 100,000 rows, validates framing even after an alarm and rejects gaps. It uses the configured service and readiness calendars. It needs no reference bytes, internal fault label or matching clean capture.

- `pending` means a reset interrupted a partially accepted word and a retry offer is still due.
- `clear` means no open retry obligation or violation in the prefix. It says nothing about future delivery or the correctness of an arbitrary payload.
- `protocol` records the first invalid offer or hold violation.
- `timeout` records the first inclusive deadline with no retry offer. A valid offer at that edge is on time. A reset there renews the obligation and retains its origin.

## Deriving the deadline

Assume eager retry, two physical trace tags, two reservation slots, drop on reset and the model's FIFO request and oldest-due response ordering. Both fixed alternating slots and round-robin give a continuously eligible trace client at least one grant per two open slots on each channel. Let Q(t,k) and R(t,k) return the absolute clock of the kth open request and response slot respectively, counting from t inclusive. Masks start at clock zero.

1. At the first partial reset r since power-on, the completed head has already returned its tag and there is no stale traffic. At most one other tag is occupied. The head can issue at I = r + 1.
2. After an earlier reset, both tags could be stale. Allow a request grant by Q(r + 1, 2), then the larger of the original and retry latencies. Call that clock D. At least one tag returns by R(D, 2), so use I = R(D, 2) + 1. A request accepted before the reset is already closer to eligibility.
3. At most one queued request can precede the eager retry. Allow two trace grants. The retry is due by T = Q(I, 4) + retry latency. Only one other tag can precede it once due. A recycled tag with positive latency cannot jump ahead again. Allow two trace returns and one registered output edge. The inclusive deadline is R(T, 4) + 1.

A new reset restarts this calculation. An unbounded sequence of resets has no unconditional finite deadline. The budget deliberately allows contention even when the peer is idle. It bounds the first offer under this model, with no guarantee about final acceptance.

## Results on synthetic traces

The [experiment](../examples/visibility.py) uses eight words, request mask `1`, response periods 5 and 8, ready mask `1011`, first latency 3 and retry latency 7. The competing client uses round-robin service. For each period it tests all 4,186 distinct reset pairs from clocks 0 through 91. A temporary C++ build skips the offset clear as in [reset attribution](RESET_ORIGIN.md). The clean C++ stream must match the independent Python predictor. The injected run must preserve the matrix, and the watchdog's first alarm must equal the first differing offer. Internal labels score the detector only.

| Response period | Activated pairs | Hidden through +16 | Longest delay | First error held | After publication | Largest budget from origin | Smallest deadline margin |
|---|---:|---:|---:|---:|---:|---:|---:|
| 5 | 2,416 | 297 | 24 | 553 | 0 | 59 | 15 |
| 8 | 2,111 | 868 | 46 | 2,111 | 339 | 94 | 8 |

The denominators differ because service changes which resets interrupt partial words. The longest delays came from resets (12, 23) with an alarm at 36 and (11, 41) with an alarm at 57. The observed maxima apply only to this sweep. A fixed +16 cutoff can leave a valid retry unresolved. Calling every unresolved prefix a failure would also penalize slow clean streams.

For each period, 32 additional cases start with consecutive resets interrupting a word and place a third reset exactly on the pair's first failing edge. All 64 moved the alarm later and exceeded +16. This deliberately stresses deadline renewal. Across pairs and directed triples there were no clean alarms, missed first differences or service timeouts. Separate [tests](../tests/test_visibility.py) force timeouts and malformed inputs and exercise 96 additional combinations of arbitration, masks, latencies and reset spacing.

These are software simulations of a specific injected fault. The control checks cannot detect every data error. The comparison contains no RTL simulation, hardware timing or area measurements.
